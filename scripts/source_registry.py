"""Time-scoped source registration, independent of collection and evidence."""
from datetime import date

def active_audits(rows, as_of):
    day = date.fromisoformat(as_of[:10])
    ids = [r['id'] for r in rows]
    if len(set(ids)) != len(ids):
        raise ValueError('duplicate registered source')
    return [r for r in rows if not r.get('registeredFrom') or date.fromisoformat(r['registeredFrom']) <= day]
