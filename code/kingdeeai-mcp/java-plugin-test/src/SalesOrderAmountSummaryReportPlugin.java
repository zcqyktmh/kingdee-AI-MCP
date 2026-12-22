package hbfy.rpt;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Date;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import kd.bos.algo.Algo;
import kd.bos.algo.DataSet;
import kd.bos.algo.DataType;
import kd.bos.algo.Row;
import kd.bos.algo.RowMetaFactory;
import kd.bos.dataentity.entity.DynamicObject;
import kd.bos.dataentity.entity.LocaleString;
import kd.bos.entity.report.AbstractReportColumn;
import kd.bos.entity.report.AbstractReportListDataPlugin;
import kd.bos.entity.report.FilterInfo;
import kd.bos.entity.report.ReportColumn;
import kd.bos.entity.report.ReportQueryParam;
import kd.bos.orm.query.QFilter;
import kd.bos.servicehelper.QueryServiceHelper;

/**
 * 销售订单与发货通知明细报表。
 *
 * 粒度为“销售订单明细 × 发货通知单”。一个订单明细分多张通知时按通知分行；
 * 尚无发货通知的订单明细也保留一行，通知单号留空、通知数量和金额为 0。
 */
public class SalesOrderAmountSummaryReportPlugin extends AbstractReportListDataPlugin {

    private static final String[] COLUMNS = {
        "hbfy_order_no", "hbfy_customer_no", "hbfy_customer_name",
        "hbfy_material_no", "hbfy_material_name", "hbfy_spec",
        "hbfy_order_qty", "hbfy_order_price", "hbfy_order_amtax",
        "hbfy_notice_no", "hbfy_notice_qty", "hbfy_notice_amtax"
    };

    private static final DataType[] TYPES = {
        DataType.StringType, DataType.StringType, DataType.StringType,
        DataType.StringType, DataType.StringType, DataType.StringType,
        DataType.BigDecimalType, DataType.BigDecimalType, DataType.BigDecimalType,
        DataType.StringType, DataType.BigDecimalType, DataType.BigDecimalType
    };

    private static final class OrderLine {
        final String orderId;
        final String entryId;
        final String orderNo;
        final String customerNo;
        final String customerName;
        final String materialId;
        final BigDecimal quantity;
        final BigDecimal taxPrice;
        final BigDecimal amountAndTax;

        OrderLine(String orderId, String entryId, String orderNo,
                  String customerNo, String customerName, String materialId,
                  BigDecimal quantity, BigDecimal taxPrice, BigDecimal amountAndTax) {
            this.orderId = orderId;
            this.entryId = entryId;
            this.orderNo = orderNo;
            this.customerNo = customerNo;
            this.customerName = customerName;
            this.materialId = materialId;
            this.quantity = quantity;
            this.taxPrice = taxPrice;
            this.amountAndTax = amountAndTax;
        }

        String key() {
            return orderId + ":" + entryId;
        }
    }

    private static final class NoticeLine {
        final String id;
        final String billNo;
        BigDecimal quantity;
        BigDecimal amountAndTax;

        NoticeLine(String id, String billNo, BigDecimal quantity, BigDecimal amountAndTax) {
            this.id = id;
            this.billNo = billNo;
            this.quantity = quantity;
            this.amountAndTax = amountAndTax;
        }
    }

    private static String id(Object value) {
        if (value instanceof DynamicObject) value = ((DynamicObject) value).getPkValue();
        return value == null ? "" : String.valueOf(value);
    }

    private static BigDecimal decimal(BigDecimal value) {
        return value == null ? BigDecimal.ZERO : value;
    }

    private static String key(String orderId, String entryId) {
        return orderId + ":" + entryId;
    }

    private static String selectedNumber(FilterInfo filter, String key) {
        if (filter == null) return "";
        Object value = filter.getValue(key);
        if (value == null) return "";
        if (value instanceof DynamicObject) {
            String number = ((DynamicObject) value).getString("number");
            if (number == null || number.isEmpty()) {
                throw new IllegalStateException("基础资料筛选值缺少编码: " + key);
            }
            return number;
        }
        throw new IllegalStateException("未识别的基础资料筛选值: " + key
            + " (" + value.getClass().getName() + ")");
    }

    private static Long selectedPk(FilterInfo filter, String key) {
        if (filter == null) return null;
        Object value = filter.getValue(key);
        if (value == null) return null;
        if (value instanceof DynamicObject) {
            Object pk = ((DynamicObject) value).getPkValue();
            if (pk instanceof Number) return ((Number) pk).longValue();
            if (pk != null) return Long.valueOf(String.valueOf(pk));
        }
        throw new IllegalStateException("未识别的基础资料筛选值: " + key
            + " (" + value.getClass().getName() + ")");
    }

    @Override
    public DataSet query(ReportQueryParam param, Object selectedObj) throws Throwable {
        final String algo = getClass().getName();
        FilterInfo filter = param == null ? null : param.getFilter();
        String customerNumber = selectedNumber(filter, "hbfy_flt_customer");
        Long materialPk = selectedPk(filter, "hbfy_flt_material");
        Date dateFrom = filter == null ? null : filter.getDate("hbfy_order_date_from");
        Date dateTo = filter == null ? null : filter.getDate("hbfy_order_date_to");
        if (dateFrom != null && dateTo != null && dateFrom.after(dateTo)) {
            throw new IllegalArgumentException("订单日期起不能晚于订单日期止");
        }
        final String orderFields =
            "id as order_id,billno as order_no,bizdate as order_date,customer.number as customer_number,"
            + "customer.name as customer_name,billentry.id as entry_id,"
            + "billentry.materialmasterid as material_id,billentry.qty as order_qty,"
            + "billentry.priceandtax as order_tax_price,"
            + "billentry.amountandtax as order_amount";

        List<QFilter> orderFilters = new ArrayList<>();
        orderFilters.add(new QFilter("billstatus", "=", "C"));
        if (!customerNumber.isEmpty()) orderFilters.add(new QFilter("customer.number", "=", customerNumber));
        if (materialPk != null) orderFilters.add(new QFilter("billentry.materialmasterid", "=", materialPk));
        if (dateFrom != null) orderFilters.add(new QFilter("bizdate", ">=", dateFrom));
        if (dateTo != null) {
            java.util.Calendar exclusiveEnd = java.util.Calendar.getInstance();
            exclusiveEnd.setTime(dateTo);
            exclusiveEnd.add(java.util.Calendar.DATE, 1);
            orderFilters.add(new QFilter("bizdate", "<", exclusiveEnd.getTime()));
        }
        DataSet orders = QueryServiceHelper.queryDataSet(algo + ".orders", "sm_salorder",
            orderFields, orderFilters.toArray(new QFilter[0]), null);

        Map<String, OrderLine> orderLines = new LinkedHashMap<>();
        Set<Long> orderIds = new LinkedHashSet<>();
        Set<Long> materialIds = new LinkedHashSet<>();
        try {
            while (orders.hasNext()) {
                Row row = orders.next();
                String orderId = id(row.get("order_id"));
                String entryId = id(row.get("entry_id"));
                String materialId = id(row.get("material_id"));
                String orderNo = row.getString("order_no");
                String customerNo = row.getString("customer_number");
                String customerName = row.getString("customer_name");

                if (orderId.isEmpty() || entryId.isEmpty() || materialId.isEmpty()) {
                    throw new IllegalStateException("销售订单明细缺少单据、分录或物料主标识");
                }
                if (orderNo == null || orderNo.isEmpty()
                    || customerNo == null || customerNo.isEmpty()
                    || customerName == null || customerName.isEmpty()) {
                    throw new IllegalStateException("销售订单缺少订单号或客户资料");
                }

                OrderLine line = new OrderLine(orderId, entryId, orderNo, customerNo, customerName,
                    materialId, decimal(row.getBigDecimal("order_qty")),
                    decimal(row.getBigDecimal("order_tax_price")),
                    decimal(row.getBigDecimal("order_amount")));
                orderLines.put(line.key(), line);
                orderIds.add(Long.valueOf(orderId));
                materialIds.add(Long.valueOf(materialId));
            }
        } finally {
            orders.close();
        }

        Map<String, String[]> materials = loadMaterials(algo, materialIds);
        Map<String, Map<String, NoticeLine>> noticesByOrderLine = loadNotices(algo, orderIds, orderLines);

        List<Object[]> rows = new ArrayList<>();
        for (OrderLine line : orderLines.values()) {
            String[] material = materials.get(line.materialId);
            if (material == null) {
                throw new IllegalStateException("无法解析物料主标识: " + line.materialId);
            }

            Map<String, NoticeLine> linkedNotices = noticesByOrderLine.get(line.key());
            if (linkedNotices == null || linkedNotices.isEmpty()) {
                rows.add(toRow(line, material, null));
                continue;
            }
            for (NoticeLine notice : linkedNotices.values()) {
                rows.add(toRow(line, material, notice));
            }
        }

        rows.sort(Comparator
            .comparing((Object[] row) -> String.valueOf(row[0]))
            .thenComparing(row -> String.valueOf(row[9]))
            .thenComparing(row -> String.valueOf(row[3])));
        return Algo.create(algo).createDataSet(rows, RowMetaFactory.createRowMeta(COLUMNS, TYPES));
    }

    private static Map<String, String[]> loadMaterials(String algo, Set<Long> materialIds) {
        Map<String, String[]> materials = new LinkedHashMap<>();
        if (materialIds.isEmpty()) return materials;

        List<Long> ids = new ArrayList<>(materialIds);
        for (int offset = 0; offset < ids.size(); offset += 500) {
            int end = Math.min(offset + 500, ids.size());
            Long[] batch = ids.subList(offset, end).toArray(new Long[0]);
            DataSet materialRows = QueryServiceHelper.queryDataSet(algo + ".materials." + offset,
                "bd_material", "masterid as material_id,number as material_number,"
                    + "name as material_name,modelnum as material_spec",
                new QFilter[] { new QFilter("masterid", "in", batch) }, null);
            try {
                while (materialRows.hasNext()) {
                    Row row = materialRows.next();
                    String materialId = id(row.get("material_id"));
                    String number = row.getString("material_number");
                    String name = row.getString("material_name");
                    String spec = row.getString("material_spec");
                    if (materialId.isEmpty() || number == null || number.isEmpty()
                        || name == null || name.isEmpty()) {
                        throw new IllegalStateException("物料主档缺少主标识、编码或名称");
                    }
                    String[] prior = materials.put(materialId,
                        new String[] { number, name, spec == null ? "" : spec });
                    if (prior != null && (!prior[0].equals(number) || !prior[1].equals(name))) {
                        throw new IllegalStateException("同一物料主标识返回了不一致的物料资料: " + materialId);
                    }
                }
            } finally {
                materialRows.close();
            }
        }
        return materials;
    }

    private static Map<String, Map<String, NoticeLine>> loadNotices(
            String algo, Set<Long> orderIds, Map<String, OrderLine> orderLines) {
        Map<String, Map<String, NoticeLine>> result = new LinkedHashMap<>();
        if (orderIds.isEmpty()) return result;

        String fields = "billno as notice_no,billentry.id as notice_entry_id,"
            + "billentry.srcbillid as source_order_id,"
            + "billentry.srcbillentryid as source_order_entry_id,"
            + "billentry.materialmasterid as notice_material_id,"
            + "billentry.qty as notice_qty,billentry.amountandtax as notice_amount";
        QFilter[] filters = {
            new QFilter("billstatus", "=", "C"),
            new QFilter("billentry.srcbillid", "in", orderIds.toArray(new Long[0]))
        };
        DataSet notices = QueryServiceHelper.queryDataSet(algo + ".notices", "sm_delivernotice",
            fields, filters, null);
        try {
            while (notices.hasNext()) {
                Row row = notices.next();
                String orderId = id(row.get("source_order_id"));
                String entryId = id(row.get("source_order_entry_id"));
                String noticeEntryId = id(row.get("notice_entry_id"));
                String noticeNo = row.getString("notice_no");
                String materialId = id(row.get("notice_material_id"));
                String orderLineKey = key(orderId, entryId);
                OrderLine orderLine = orderLines.get(orderLineKey);

                // Ignore notice lines whose source relationship is not one of the loaded order lines.
                if (orderLine == null) continue;
                if (noticeEntryId.isEmpty() || noticeNo == null || noticeNo.isEmpty()) {
                    throw new IllegalStateException("已审核发货通知明细缺少单据号或分录主键");
                }
                if (!materialId.isEmpty() && !Objects.equals(materialId, orderLine.materialId)) {
                    throw new IllegalStateException("发货通知物料与来源销售订单明细不一致: " + noticeNo);
                }

                Map<String, NoticeLine> linked = result.computeIfAbsent(orderLineKey,
                    ignored -> new LinkedHashMap<>());
                NoticeLine notice = linked.get(noticeEntryId);
                BigDecimal quantity = decimal(row.getBigDecimal("notice_qty"));
                BigDecimal amount = decimal(row.getBigDecimal("notice_amount"));
                if (notice == null) {
                    linked.put(noticeEntryId,
                        new NoticeLine(noticeEntryId, noticeNo, quantity, amount));
                } else {
                    if (!notice.billNo.equals(noticeNo)) {
                        throw new IllegalStateException("同一通知分录返回了不一致的单据编号: " + noticeEntryId);
                    }
                    notice.quantity = notice.quantity.add(quantity);
                    notice.amountAndTax = notice.amountAndTax.add(amount);
                }
            }
        } finally {
            notices.close();
        }
        return result;
    }

    private static Object[] toRow(OrderLine line, String[] material, NoticeLine notice) {
        return new Object[] {
            line.orderNo,
            line.customerNo,
            line.customerName,
            material[0],
            material[1],
            material[2],
            line.quantity,
            line.taxPrice,
            line.amountAndTax,
            notice == null ? "" : notice.billNo,
            notice == null ? BigDecimal.ZERO : notice.quantity,
            notice == null ? BigDecimal.ZERO : notice.amountAndTax
        };
    }

    @Override
    public List<AbstractReportColumn> getColumns(List<AbstractReportColumn> columns) throws Throwable {
        List<AbstractReportColumn> result = columns == null ? new ArrayList<>() : columns;
        String[][] specs = {
            { "订单号", "hbfy_order_no", ReportColumn.TYPE_TEXT },
            { "客户编码", "hbfy_customer_no", ReportColumn.TYPE_TEXT },
            { "客户名称", "hbfy_customer_name", ReportColumn.TYPE_TEXT },
            { "物料编码", "hbfy_material_no", ReportColumn.TYPE_TEXT },
            { "物料名称", "hbfy_material_name", ReportColumn.TYPE_TEXT },
            { "规格型号", "hbfy_spec", ReportColumn.TYPE_TEXT },
            { "订单数量", "hbfy_order_qty", ReportColumn.TYPE_QTY },
            { "订单含税单价", "hbfy_order_price", ReportColumn.TYPE_AMOUNT },
            { "订单价税合计", "hbfy_order_amtax", ReportColumn.TYPE_AMOUNT },
            { "发货通知单号", "hbfy_notice_no", ReportColumn.TYPE_TEXT },
            { "发货通知单数量", "hbfy_notice_qty", ReportColumn.TYPE_QTY },
            { "发货通知单价税合计", "hbfy_notice_amtax", ReportColumn.TYPE_AMOUNT }
        };
        for (String[] spec : specs) {
            ReportColumn column = new ReportColumn();
            column.setCaption(new LocaleString(spec[0]));
            column.setFieldKey(spec[1]);
            column.setFieldType(spec[2]);
            column.setWidth(new LocaleString(spec[2].equals(ReportColumn.TYPE_TEXT) ? "140" : "130"));
            if (ReportColumn.TYPE_AMOUNT.equals(spec[2]) || ReportColumn.TYPE_QTY.equals(spec[2])) {
                column.setScale(2);
                column.setZeroShow(true);
            }
            result.add(column);
        }
        return result;
    }
}
