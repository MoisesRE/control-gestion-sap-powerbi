import json, os, re, sys, glob
sys.stdout.reconfigure(encoding='utf-8')
root = sys.argv[1]
sm = os.path.join(root, 'CostosABC.SemanticModel', 'definition', 'tables')
rep = os.path.join(root, 'CostosABC.Report', 'definition')
# model fields
model = {}
for f in glob.glob(os.path.join(sm, '*.tmdl')):
    txt = open(f, encoding='utf-8').read()
    t = re.search(r'^table\s+(.+)$', txt, re.M).group(1).strip().strip("'")
    names = set()
    for m in re.finditer(r'^\t(column|measure)\s+(\'[^\']+\'|[^\s=]+)', txt, re.M):
        names.add(m.group(2).strip("'"))
    model[t] = names
def walk(o, out):
    if isinstance(o, dict):
        for k in ('Column', 'Measure', 'Aggregation', 'HierarchyLevel'):
            pass
        if 'Property' in o and 'Expression' in o:
            e = o['Expression']
            ent = None
            if 'SourceRef' in e: ent = e['SourceRef'].get('Entity') or e['SourceRef'].get('Source')
            out.append((ent, o['Property']))
        if 'Hierarchy' in o and isinstance(o['Hierarchy'], str):
            out.append(('HIER', o['Hierarchy']))
        if 'Entity' in o and isinstance(o['Entity'], str):
            out.append(('ENT', o['Entity']))
        for v in o.values(): walk(v, out)
    elif isinstance(o, list):
        for v in o: walk(v, out)
order = json.load(open(os.path.join(rep, 'pages', 'pages.json'), encoding='utf-8'))['pageOrder']
for pid in order + [p for p in os.listdir(os.path.join(rep,'pages')) if p not in order and p!='pages.json']:
    pj = os.path.join(rep, 'pages', pid, 'page.json')
    if not os.path.exists(pj): continue
    p = json.load(open(pj, encoding='utf-8'))
    W, H = p.get('width'), p.get('height')
    pf = []; walk(p.get('filterConfig', {}), pf)
    print(f"\n### {p.get('displayName')} [{pid}] {W}x{H} vis={p.get('visibility')} type={p.get('type')} binding={p.get('pageBinding',{}).get('type')}")
    print("  page filters:", sorted(set(f"{a}.{b}" for a,b in pf if a not in ('ENT','HIER'))))
    vis = []
    for vf in sorted(glob.glob(os.path.join(rep, 'pages', pid, 'visuals', '*', 'visual.json'))):
        v = json.load(open(vf, encoding='utf-8'))
        pos = v.get('position', {}); vv = v.get('visual', {}) or {}
        typ = vv.get('visualType') or ('GROUP' if 'visualGroup' in v else '?')
        refs = []; walk(vv.get('query', {}), refs)
        frefs = []; walk(v.get('filterConfig', {}), frefs)
        # title
        title = None
        try:
            for t in vv['visualContainerObjects']['title']:
                tx = t['properties'].get('text')
                if tx: title = json.dumps(tx['expr'], ensure_ascii=False)[:90]
        except Exception: pass
        if typ == 'textbox':
            try:
                paras = vv['objects']['general'][0]['properties']['paragraphs']
                title = 'TXT:' + ' | '.join(r.get('value','') for pa in paras for r in pa.get('textRuns',[]))[:90]
            except Exception: pass
        fields = sorted(set(f"{a}.{b}" for a,b in refs if a not in ('ENT','HIER')))
        bad = []
        for a,b in refs + frefs + pf:
            if a in ('ENT', 'HIER') : 
                if a=='HIER' or (b not in model and not b.startswith('_')): pass
                continue
            if a is None: continue
            if a not in model and len(a)>2: bad.append(f"{a}.{b}(tabla)")
            elif a in model and b not in model[a]: bad.append(f"{a}.{b}")
        raw = json.dumps(v)
        flags = []
        if 'LocalDateTable' in raw or 'DateHierarchy' in raw or "'Date Hierarchy'" in raw: flags.append('LOCALDATE/HIER')
        x,y,w,h = pos.get('x',0),pos.get('y',0),pos.get('width',0),pos.get('height',0)
        if x+w > W+1 or y+h > H+1 or x<0 or y<0: flags.append('FUERA_LIENZO')
        if y+h > 720 and H==720: pass
        hidden = v.get('isHidden')
        cf = 'rules' in raw or '"conditional' in raw.lower() or 'FillRule' in raw
        tt = None
        try: tt = vv['visualContainerObjects'].get('visualTooltip') 
        except: pass
        ttp = 'tooltip' in raw.lower() and 'ReportPage' in raw
        act = 'visualLink' in raw or '"action"' in raw
        nf = len(v.get('filterConfig',{}).get('filters',[]))
        vis.append((v.get('name'),typ,x,y,w,h,v.get('parentGroupName'),hidden))
        print(f"  - {typ:22s} ({x:.0f},{y:.0f},{w:.0f}x{h:.0f}) z={pos.get('z')} grp={v.get('parentGroupName')} hid={hidden} cf={cf} ttPage={ttp} link={act} vfilt={nf} {('T='+title) if title else ''}")
        if fields: print("      campos:", ', '.join(fields)[:400])
        if bad: print("      !! CAMPOS INEXISTENTES:", sorted(set(bad)))
        if flags: print("      !!", flags)
    # overlaps (exclude groups and textbox/shape backgrounds)
    for i in range(len(vis)):
        for j in range(i+1, len(vis)):
            a, b = vis[i], vis[j]
            if 'GROUP' in (a[1], b[1]) or a[6] or b[6]: continue
            if a[1] in ('shape','basicShape','image') or b[1] in ('shape','basicShape','image'): continue
            ox = min(a[2]+a[4], b[2]+b[4]) - max(a[2], b[2]); oy = min(a[3]+a[5], b[3]+b[5]) - max(a[3], b[3])
            if ox > 5 and oy > 5:
                print(f"  ~ SOLAPE {a[1]}({a[0][:6]}) x {b[1]}({b[0][:6]}) {ox:.0f}x{oy:.0f}px")
