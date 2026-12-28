"""Recover one local path, topic or attachment without reverting unrelated work."""
from datetime import datetime
import re

from academy import validate, read_backup


def history(db):
    return db.conn.execute('SELECT id,title,stamp FROM removed ORDER BY id DESC').fetchall()


def _find(entries, key, message):
    for entry in entries:
        if entry['id']==key:
            return entry
    raise ValueError(message)


def _slice(state, tasks, roots, item_id=''):
    ids={t['id'] for t in tasks}
    items=[x for x in state['items'] if (x['id']==item_id if item_id else x['lesson'] in ids)]
    item_ids={x['id'] for x in items}
    files={t['root']+'/'+t['path'].casefold() for t in tasks if t['root']}
    return dict(items=items, managed=[lid for lid in state['managed'] if lid in ids],
                grades={lid:g for lid,g in state['grades'].items() if lid in ids},
                marks={k:v for k,v in state['marks'].items()
                       if k in item_ids or k in files or k.partition('/')[0] in roots})


def _subtract(state, part):
    items={x['id'] for x in part['items']}
    ids=set(part['managed'])
    return dict(budget=state['budget'],items=[x for x in state['items'] if x['id'] not in items],
                managed=[x for x in state['managed'] if x not in ids],
                grades={k:v for k,v in state['grades'].items() if k not in part['grades']},
                marks={k:v for k,v in state['marks'].items() if k not in part['marks']})


def remove(db, pid, *, lid='', item_id='', confirmed=False):
    """Delete only the named object. Stale selections never fall back to a wider scope."""
    if not confirmed:
        raise PermissionError('حذف نیاز به تأیید دارد.')
    if not pid or pid!=db.pid:
        raise ValueError('درس انتخابی تغییر کرده است. دوباره انتخاب کن.')
    name=db.cfg['name']
    tasks=db.tasks
    roots=set(db.roots)
    if item_id:
        x=_find(db.study['items'],item_id,'این منبع در برنامه نیست.')
        if x['lesson']!=lid or not any(t['id']==lid for t in tasks):
            raise ValueError('این مورد به مبحث انتخاب‌شده تعلق ندارد.')
        tasks,roots=[],set()
        title='منبع یا کار · '+name+' / '+x['title']
    elif lid:
        t=_find(tasks,lid,'مبحث پیدا نشد.')
        if len(tasks)==1:
            raise ValueError('این تنها مبحث است. برای برداشتن کل درس، از کنار نام آن «حذف» را بزن.')
        tasks,roots=[t],set()
        title='مبحث · '+name+' / '+t['title']
    else:
        title='مسیر · '+name
        # A local folder referenced by another path may still own bookmarks.
        roots-={r['id'] for k,p in db.plans.items() if k!=pid for r in p['roots']}
    state=_subtract(db.study,_slice(db.study,tasks,roots,item_id))
    file=db.backup('before-detach' if item_id else 'before-delete')
    read_backup(file)  # No mutation unless the snapshot really is readable.
    with db.conn:
        if not item_id:
            if lid:
                changed=db.conn.execute('DELETE FROM lessons WHERE id=? AND plan=?',(lid,pid))
            else:
                changed=db.conn.execute('DELETE FROM plans WHERE id=?',(pid,))
                db._select(next((k for k in db.plans if k!=pid),''))
            if changed.rowcount!=1:
                raise ValueError('انتخاب تغییر کرده است.')
        db._write_study(state)
        row=db.conn.execute('INSERT INTO removed(title,stamp,pid,lid,item,filename) VALUES (?,?,?,?,?,?)',
                            (title,datetime.now().isoformat(timespec='minutes'),pid,lid,item_id,file.name))
    db.reload()
    return row.lastrowid


def _insert(data, originals, restored):
    """Keep new edits; insert a recovered lesson just before its next surviving neighbour."""
    key=restored['id']
    order=[t['id'] for t in originals]
    after=set(order[order.index(key)+1:])
    pos=next((i for i,t in enumerate(data) if t['id'] in after),len(data))
    return data[:pos]+[restored]+data[pos:]


def recover(db, token, *, confirmed=False):
    if not confirmed:
        raise PermissionError('برگرداندن نیاز به تأیید دارد.')
    rec=db.conn.execute('SELECT pid,lid,item,filename FROM removed WHERE id=?',(token,)).fetchone()
    if not rec:
        raise ValueError('این مورد قبلاً برگشته یا در فهرست نیست.')
    pid,lid,iid,filename=rec
    if not re.fullmatch(r'before-(?:detach|delete)-[0-9]{8}-[0-9]{6}-[0-9]{6}\.json',filename):
        raise ValueError('نام پشتیبان معتبر نیست.')
    saved=read_backup(db.backups/filename)
    rec=next((p for p in saved['plans'] if p['config']['id']==pid),None)
    if rec is None or 'study' not in saved or saved['active']!=pid:
        raise ValueError('نسخهٔ پشتیبان متعلق به این درس نیست.')
    live=db.snapshot()
    current=next((p for p in live['plans'] if p['config']['id']==pid),None)
    if not current and (iid or lid):
        raise ValueError('اول درس «'+rec['config']['name']+'» را برگردان.')
    if iid:
        _find(current['lessons'],lid,'اول مبحث این منبع را برگردان.')
        x=_find(saved['study']['items'],iid,'منبع در پشتیبان نیست.')
        if x['lesson']!=lid:
            raise ValueError('این مورد به مبحث انتخاب‌شده تعلق ندارد.')
        part=_slice(saved['study'],[],set(),iid)
    elif lid:
        t=_find(rec['lessons'],lid,'مبحث در پشتیبان نیست.')
        if any(x['id']==lid or (t['path'] and x['root']==t['root'] and
                x['path'].casefold()==t['path'].casefold()) for x in current['lessons']):
            raise ValueError('این مبحث یا فایل آن از قبل در همین مسیر است.')
        current['lessons']=_insert(current['lessons'],rec['lessons'],t)
        part=_slice(saved['study'],[t],set())
    else:
        if current:
            raise ValueError('این درس از قبل در برنامه است.')
        names={p['name'].strip().casefold() for p in db.plans.values()}
        if rec['config']['name'].strip().casefold() in names:
            raise ValueError('درسی با این نام وجود دارد. اول نام درس فعلی را تغییر بده.')
        current=rec
        live['plans'].append(current)
        part=_slice(saved['study'],rec['lessons'],{r['id'] for r in rec['config']['roots']})
    state=live['study']
    if {a['id'] for a in part['items']}.intersection(a['id'] for a in state['items']):
        raise ValueError('این منبع از قبل در برنامه است.')
    merged=dict(budget=state['budget'],managed=state['managed']+part['managed'],
                items=state['items']+part['items'],marks={**part['marks'],**state['marks']},
                grades={**part['grades'],**state['grades']})
    validate({**live,'active':pid,'study':merged})
    if db.pid:
        db.backup('before-recover')
    with db.conn:
        if not iid:
            db._write(current['config'],current['lessons'])
        db._write_study(merged)
        db._select(pid)
        db.conn.execute('DELETE FROM removed WHERE id=?',(token,))
    db.reload()
    return lid
