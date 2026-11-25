from __future__ import annotations
import json, re, sys
from pathlib import Path


def zh(value):
    if isinstance(value, dict):
        return value.get('zh_CN') or value.get('zh_TW') or value.get('en_US') or next((v for v in value.values() if isinstance(v, str)), '')
    return value or ''


def field(item, prefix, kind):
    if kind == 'path':
        name = item.get('req_path_name') or ''
        desc = item.get('req_path_desc')
        return {'name': name, 'required': bool(item.get('req_path_required')), 'type': item.get('req_path_type') or 'string', 'description': zh(desc), 'example': item.get('req_path_example') or '', 'default': item.get('req_path_default') or ''}
    if kind == 'query':
        name = item.get('req_query_name') or ''
        return {'name': name, 'required': bool(item.get('req_query_required')), 'type': item.get('req_query_type') or 'string', 'description': zh(item.get('req_query_desc')), 'example': item.get('req_query_example') or '', 'default': item.get('req_query_default') or '', 'is_array': bool(item.get('req_query_is_array'))}
    if kind == 'body':
        name = item.get('req_body_name') or ''
        return {'name': name, 'full_name': item.get('req_body_full_name') or name, 'parent': item.get('pid', 0), 'required': bool(item.get('req_body_required')), 'type': item.get('req_body_type') or 'string', 'description': zh(item.get('req_body_desc')), 'example': item.get('req_body_example') or '', 'is_array': bool(item.get('req_body_is_array'))}
    name = item.get('resp_body_name') or ''
    return {'name': name, 'full_name': item.get('resp_body_full_name') or name, 'parent': item.get('pid', 0), 'type': item.get('resp_body_type') or 'string', 'description': zh(item.get('resp_body_desc')), 'example': item.get('resp_body_example') or '', 'is_array': bool(item.get('resp_body_is_array'))}


def parse_record(header, record):
    method = (record.get('method') or '').upper()
    route_key = (record.get('route_unique_key') or '').strip()
    parts = route_key.split(None, 1)
    if len(parts) != 2:
        raise ValueError(f"missing route_unique_key for {record.get('number')}")
    path = parts[1]
    if parts[0].upper() != method:
        raise ValueError(f"method mismatch for {record.get('number')}: {parts[0]} vs {method}")
    path_items = sorted(record.get('open_rest_req_paths') or [], key=lambda x: x.get('seq', 0))
    route_ph = re.findall(r'\{([^}]+)\}', path)
    resource_ph = re.findall(r'\{([^}]+)\}', record.get('resource_path') or '')
    if len(path_items) > len(route_ph):
        raise ValueError(f"too many path parameter definitions for {record.get('number')}")
    path_params = []
    for index, placeholder in enumerate(route_ph):
        if index < len(path_items):
            f = field(path_items[index], '', 'path')
        else:
            name = resource_ph[index] if index < len(resource_ph) else placeholder
            f = {'name': name, 'required': True, 'type': 'string', 'description': '路径参数', 'example': '', 'default': ''}
        f['placeholder'] = placeholder
        path_params.append(f)
    app = record.get('app') or {}
    cloud = app.get('bizcloud') or {}
    return {
        'number': str(record.get('number') or header.get('number') or ''),
        'name': zh(record.get('name')),
        'description': zh(record.get('description')),
        'method': method,
        'path': path,
        'resource_path': record.get('resource_path') or '',
        'app_number': app.get('number') or '',
        'app_name': zh(app.get('name')),
        'cloud_number': cloud.get('number') or '',
        'cloud_name': zh(cloud.get('name')),
        'kind': record.get('type') or '',
        'status': record.get('status') or '',
        'enabled': record.get('enable') or '',
        'path_params': path_params,
        'query_params': [field(x, '', 'query') for x in sorted(record.get('open_rest_req_querys') or [], key=lambda x: x.get('seq', 0))],
        'body_params': [field(x, '', 'body') for x in sorted(record.get('open_rest_req_body') or [], key=lambda x: x.get('seq', 0))],
        'response_params': [field(x, '', 'response') for x in sorted(record.get('open_rest_resp_body') or [], key=lambda x: x.get('seq', 0))],
    }


def main(src, dst):
    text = Path(src).read_text(encoding='utf-8-sig')
    out = []
    for lineno, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            left, right = line.split('@ISC@', 1)
            header = json.loads(left.strip()[1:-1])
            record = json.loads(right)
            api = parse_record(header, record)
            if not api['number']:
                raise ValueError('empty API number')
            out.append(api)
        except Exception as exc:
            raise RuntimeError(f'Invalid DTS record at line {lineno}: {exc}') from exc
    numbers = [x['number'] for x in out]
    if len(numbers) != len(set(numbers)):
        raise ValueError('duplicate API numbers')
    Path(dst).write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'count': len(out), 'unique_numbers': len(set(numbers)), 'sales_order_query': next((x for x in out if x['number']=='sm_salorderquery'), None)}, ensure_ascii=False))

if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('usage: import_dts.py source.dts output.json')
    main(sys.argv[1], sys.argv[2])
