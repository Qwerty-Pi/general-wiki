import argparse, json, re
from pathlib import Path
from bs4 import BeautifulSoup
DURATION=18000
FREEZE=3600 # assumed; override if necessary
parser = argparse.ArgumentParser(description='Convert a saved NWERC DOMjudge HTML scoreboard to JSON (offline).')
parser.add_argument('html', type=Path, help='Downloaded scoreboard HTML file')
parser.add_argument('-o', '--output', type=Path, default=Path('nwerc-2026.json'))
args = parser.parse_args()
html = args.html.read_bytes()
soup=BeautifulSoup(html,'html.parser')
submissions=[]
rows=0
for row in soup.select('tr'):
    teamcell=row.select_one('td.scoretn')
    cells=row.select('td.score_cell')
    if not teamcell or len(cells)!=12: continue
    # DOMjudge usually uses a team name followed by an affiliation in .univ
    university=teamcell.select_one('.univ, .affiliation, .team-affiliation')
    if university:
        uni=university.get_text(' ',strip=True)
        university.extract()
    else:
        logo=row.select_one('td.scoreaf img')
        uni=(logo.get('alt') or logo.get('title') or '') if logo else ''
    team=teamcell.get_text(' ',strip=True)
    if not uni or not team: raise ValueError(f'Cannot identify team/affiliation: {row}')
    rows+=1
    for task,cell in zip('ABCDEFGHIJKL',cells):
        text=cell.get_text(' ',strip=True)
        m=re.search(r'(\d+)\s+tr(?:y|ies)',text)
        if not m: continue
        attempts=int(m[1])
        if not attempts: continue
        prefix=text[:m.start()].strip()
        correct=bool(re.search(r'\bscore_correct\b',str(cell))) or bool(re.fullmatch(r'\d+',prefix))
        pending='score_pending' in str(cell)
        if pending: raise ValueError('Scoreboard is not final')
        if correct:
            minute=re.search(r'\d+',prefix)
            if not minute: raise ValueError(f'Missing acceptance time: {text}')
            end=int(minute[0])*60
            wrong=attempts-1
        else:
            end=DURATION-1
            wrong=attempts
        for i in range(wrong):
            # Synthetic times, evenly spaced before acceptance / contest end.
            t=max(0,(end*(i+1))//(wrong+1))
            submissions.append(dict(university=uni,team=team,task=task,verdict='rejected',time=t))
        if correct:
            submissions.append(dict(university=uni,team=team,task=task,verdict='accepted',time=end))
if not rows or not submissions: raise RuntimeError('No scoreboard rows parsed; inspect DOMjudge HTML selectors.')
submissions.sort(key=lambda s:s['time'])
data=dict(name='Northwestern Europe Regional Contest 2026',tasks=list('ABCDEFGHIJKL'),duration=DURATION,freeze=FREEZE,submissions=submissions)
with args.output.open('w',encoding='utf-8') as f: json.dump(data,f,ensure_ascii=False,indent=4)
print(f'{rows} teams; {len(submissions)} submissions -> {args.output}')
