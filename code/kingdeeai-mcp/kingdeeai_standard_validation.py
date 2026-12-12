"""Validate the published standard API request parameter hierarchy."""
import re

def validate_required(detail, body):
    required = []
    active = False
    columns = None
    for line in str(detail or '').splitlines():
        if '请求体参数' in line:
            active = True
            continue
        if active and line.startswith('## '):
            break
        if not active or not line.startswith('|'):
            continue
        cols = [re.sub(r'<[^>]+>', '', c).replace('&nbsp;', ' ').strip()
                for c in line.strip().strip('|').split('|')]
        if '参数名称' in cols and '层级' in cols and '必填' in cols:
            columns = (cols.index('参数名称'), cols.index('必填'), cols.index('层级'),
                       cols.index('参数类型') if '参数类型' in cols else 1)
            continue
        name_idx, required_idx, level_idx, type_idx = columns or (0, 2, 4, 1)
        if len(cols) > max(name_idx, required_idx, level_idx, type_idx):
            name = cols[name_idx]
            if cols[required_idx] in ('是', '必填') and name and not name.startswith('-'):
                array_type = bool(re.match(r'^(?:List|Array)(?:$|[\s<\[])', cols[type_idx], re.I))
                required.append((name, cols[level_idx], array_type))
    if required and not isinstance(body, dict):
        raise ValueError('该接口需要 JSON 请求体，请先查看官方参数结构。')
    for name, level, array_type in required:
        # Some batch specs label the root data array as level 1.
        # It is the batch envelope, not a field of each item.
        if name == 'data' and level == '1' and array_type:
            value = body.get('data')
            if not isinstance(value, list) or not value or any(not isinstance(x, dict) for x in value):
                raise ValueError('缺少官方必填请求参数：data（层级 1）；请提供非空对象数组。')
            continue
        if level == '0':
            target = body
        elif level == '1':
            target = body.get('data', body)
        else:
            continue
        targets = target if isinstance(target, list) else [target]
        if not targets or any(not isinstance(item, dict) or name not in item for item in targets):
            raise ValueError(f'缺少官方必填请求参数：{name}（层级 {level}）；请先查看官方结构。')
