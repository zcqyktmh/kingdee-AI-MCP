"""销售汇总的纯聚合逻辑（不依赖 MCP/网络，便于单元测试）。"""
from __future__ import annotations

from typing import Any

GROUP_KEYS = {"customer", "material", "month", "day", "customer_material", "none"}


def _bucket(result: dict[str, dict[str, Any]], key: str, label: str) -> dict[str, Any]:
    return result.setdefault(key, {"label": label, "bills": set(), "qty": 0.0, "amount": 0.0,
                                  "amount_with_tax": 0.0, "units": set()})


def filter_material_rows(rows: list[dict[str, Any]], material_numbers: list[str], label: str) -> list[dict[str, Any]]:
    """保留目标物料明细；无法识别明细时拒绝返回不完整汇总。"""
    wanted = {str(number).strip() for number in material_numbers if str(number).strip()}
    if not wanted:
        raise ValueError("material_number 不能只包含空值")
    result = []
    for row in rows:
        entries = row.get("billentry")
        if not isinstance(entries, list) or not entries:
            raise ValueError(f"{label}缺少物料明细，无法按物料准确筛选；请使用明细接口或缩小查询范围")
        selected = []
        for entry in entries:
            if not isinstance(entry, dict):
                raise ValueError(f"{label}包含无效明细，无法按物料准确筛选")
            number = entry.get("material_number") or entry.get("material_masterid_number")
            if not number:
                raise ValueError(f"{label}明细缺少物料编码，无法按物料准确筛选")
            if str(number) in wanted:
                selected.append(entry)
        if selected:
            result.append({**row, "billentry": selected})
    return result


def sum_sales_rows(rows: list[dict[str, Any]], group_by: str) -> dict[str, dict[str, Any]]:
    """把销售订单/销售出库单据按客户、物料或日期分桶，数量与金额逐行累加。"""
    if group_by not in GROUP_KEYS:
        raise ValueError(f"group_by 只能是 {'/'.join(sorted(GROUP_KEYS))}")
    result: dict[str, dict[str, Any]] = {}
    for row in rows:
        date_value = str(row.get("bizdate") or row.get("biztime") or "")
        customer_number = str(row.get("customer_number") or "")
        customer_name = str(row.get("customer_name") or customer_number)
        entries = row.get("billentry") or []
        bill_number = str(row.get("billno") or row.get("id") or "")
        targets: list[tuple[dict[str, Any], dict[str, Any] | None]] = []
        if group_by == "none":
            targets = [(_bucket(result, "ALL", "全部"), None)]
        elif group_by == "customer":
            targets = [(_bucket(result, customer_number or "UNKNOWN", customer_name or "未知客户"), None)]
        elif group_by == "month":
            key = date_value[:7] or "UNKNOWN"
            targets = [(_bucket(result, key, key), None)]
        elif group_by == "day":
            key = date_value[:10] or "UNKNOWN"
            targets = [(_bucket(result, key, key), None)]
        else:
            for entry in entries:
                material_number = str(entry.get("material_number") or entry.get("material_masterid_number") or "UNKNOWN")
                material_name = str(entry.get("material_name") or entry.get("material_masterid_name") or material_number)
                if group_by == "material":
                    targets.append((_bucket(result, material_number, material_name), entry))
                else:  # customer_material
                    label = f"{customer_name} / {material_name}"
                    targets.append((_bucket(result, f"{customer_number or 'UNKNOWN'}|{material_number}", label), entry))
        for target, entry in targets:
            target["bills"].add(bill_number)
            for item in ([entry] if entry is not None else entries):
                target["qty"] += float(item.get("qty") or item.get("baseqty") or 0)
                target["amount"] += float(item.get("amount") or 0)
                target["amount_with_tax"] += float(item.get("amountandtax") or item.get("amount") or 0)
                unit = str(item.get("unit_number") or "")
                if unit:
                    target["units"].add(unit)
    return result


def merge_stages(
    orders: dict[str, dict[str, Any]],
    outbounds: dict[str, dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """把下单与发货两个阶段合并成汇总行，并返回合计。"""
    empty = {"label": "", "bills": set(), "qty": 0.0, "amount": 0.0, "amount_with_tax": 0.0, "units": set()}
    rows: list[dict[str, Any]] = []
    for key in sorted(set(orders) | set(outbounds)):
        order = orders.get(key, empty)
        outbound = outbounds.get(key, empty)
        label = order["label"] if key in orders else outbound["label"]
        units = sorted(order.get("units", set()) | outbound.get("units", set()))
        rows.append({
            "key": key,
            "label": label,
            "units": units,
            "order_bills": len(order["bills"]),
            "order_qty": round(order["qty"], 4),
            "order_amount": round(order["amount"], 2),
            "order_amount_with_tax": round(order["amount_with_tax"], 2),
            "outbound_bills": len(outbound["bills"]),
            "outbound_qty": round(outbound["qty"], 4),
            "outbound_amount": round(outbound["amount"], 2),
            "outbound_amount_with_tax": round(outbound["amount_with_tax"], 2),
            "period_order_minus_outbound_qty": round(order["qty"] - outbound["qty"], 4),
        })
    rows.sort(key=lambda item: (-item["order_amount_with_tax"], item["key"]))
    all_units = sorted({unit for item in rows for unit in item["units"]})
    totals = {
        "units": all_units,
        "mixed_units": len(all_units) > 1,
        "order_qty": round(sum(item["order_qty"] for item in rows), 4),
        "order_amount": round(sum(item["order_amount"] for item in rows), 2),
        "order_amount_with_tax": round(sum(item["order_amount_with_tax"] for item in rows), 2),
        "outbound_qty": round(sum(item["outbound_qty"] for item in rows), 4),
        "outbound_amount": round(sum(item["outbound_amount"] for item in rows), 2),
        "outbound_amount_with_tax": round(sum(item["outbound_amount_with_tax"] for item in rows), 2),
        "period_order_minus_outbound_qty": round(sum(item["period_order_minus_outbound_qty"] for item in rows), 4),
    }
    return rows, totals
