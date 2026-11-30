import re,glob,sys,html,csv
rows={}
for f in sorted(glob.glob(sys.argv[1]+'/*.html')):
    b=open(f,'rb').read()
    t=b.decode('utf-16') if b[:2] in (b'\xff\xfe',b'\xfe\xff') else b.decode('utf-8','ignore')
    sec=t.split('Positions')[1].split('Orders')[0]
    for tr in re.findall(r'<tr[^>]*>(.*?)</tr>',sec,re.S):
        cells=[html.unescape(re.sub(r'<[^>]+>','',c)).strip() for c in re.findall(r'<td[^>]*>(.*?)</td>',tr,re.S)]
        cells=[c for c in cells if c!='']
        if len(cells)>=13 and re.match(r'\d{4}\.\d\d',cells[0]):
            rows[cells[1]]=cells[:13]
w=csv.writer(open(sys.argv[2],'w',newline=''))
w.writerow('open_time,pos,symbol,type,vol,open,sl,tp,close_time,close,comm,swap,profit'.split(','))
for r in sorted(rows.values()): w.writerow(r)
print(len(rows))
