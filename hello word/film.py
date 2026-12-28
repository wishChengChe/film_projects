#!/usr/bin/env python3
"""本地项目工具。只读写本地制作资料，无网络提交入口。"""
from pathlib import Path
import argparse, datetime, hashlib, json, re, shutil, subprocess, sys, uuid, math
from html import escape
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parent
STAGES=dict(story="剧本",design="美术与声音设计",shots="分镜",assets="参考素材",clips="视频镜头",final="后期成片")
def check(ok,msg):
    if not ok: raise ValueError(msg)
def read(p):return json.loads(p.read_text())
def save(p,obj):
    p.parent.mkdir(exist_ok=True,parents=True)
    tmp=p.with_name('.'+uuid.uuid4().hex)
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
    tmp.replace(p)
def stamp():return datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
def digest(paths):
    h=hashlib.sha256()
    for p in sorted(set(paths)):
        h.update(str(p.relative_to(ROOT)).encode()+b'\0')
        with p.open('rb') as f:
            for block in iter(lambda:f.read(1048576),b''): h.update(block)
    return h.hexdigest()
def safe(x):
    check(re.fullmatch(r'[\w-]{1,48}',x),'名称请用中英文、数字、下划线或短横线')
    return x
def make(p,idea):
    check(idea.strip(),'需要创意内容')
    check(not p.exists(),'该集已存在，已保留原文件')
    for sub in ['images','clips','audio','reviews','exports','packages','previews']: (p/sub).mkdir(parents=True)
    b=p.parent.parent/'bible/bible.md'
    b.parent.mkdir(exist_ok=True)
    if not b.exists():b.write_text('# 全剧设定\n\n记录世界规则、画风、人物关系、音色与跨集事件。\n')
    (p/'script.md').write_text(idea.strip()+'\n')
    for name in ['script-breakdown','reference-index','motion-prompts','sound-design']:
        (p/(name+'.md')).touch()
    save(p/'storyboard.json',[dict(id='SH001',seconds=5,prompt='',refs=[],subtitle='')])
    save(p/'mix.json',[])
def board(p):
    rows=read(p/'storyboard.json')
    check(isinstance(rows,list) and rows,'分镜为空')
    seen=set()
    for s in rows:
        k=s['id']
        check(re.fullmatch('SH[0-9]{3,6}',k) and k not in seen,'镜号无效或重复 '+k)
        seen.add(k)
        check(type(s['seconds']) in (int,float) and 0.5<=s['seconds']<=60 and abs(s['seconds']*24-round(s['seconds']*24))<1e-6,k+' 时长需在 0.5～60 秒且对齐 24fps')
        check(s['prompt'].strip() and isinstance(s['refs'],list) and s['refs'],k+' 缺提示词或参考图')
        for name in s['refs']:check(re.fullmatch(r'[\w-]+\.(png|jpg|jpeg|webp)',name),'参考图名无效')
        check(isinstance(s['subtitle'],str) and '\n' not in s['subtitle'],'每镜支持一行字幕')
        cues=s.get('subtitle_cues',[])
        check(isinstance(cues,list) and not (cues and s['subtitle']),k+' 字幕格式冲突')
        end=0
        for cue in cues:
            check(isinstance(cue,dict) and all(type(cue.get(t)) in (int,float) for t in ('start','end'))
                  and end<=cue['start']<cue['end']<=s['seconds'],k+' 字幕越界、重叠或时间无效')
            check(isinstance(cue.get('text'),str) and len(cue['text'].splitlines())==1
                  and cue['text'].strip() and '\n' not in cue['text'] and '\r' not in cue['text'],k+' 字幕需为非空单行')
            end=cue['end']
    return rows
def probe(path):
    return json.loads(subprocess.check_output(['ffprobe','-protocol_whitelist','file','-v','error','-show_streams','-show_format','-of','json',str(path)]))
def need(f):
    check(f.is_file() and f.stat().st_size>0 and f.resolve().is_relative_to(ROOT),f'缺失或无效 {f.name}')
    return f
def tracks(p,seconds):
    rows=read(p/'mix.json')
    check(isinstance(rows,list),'mix.json 应是数组')
    for t in rows:
        check(re.fullmatch(r'[\w-]+\.(wav|mp3|m4a|flac)',t['file']),'音轨文件名无效')
        check(0<=t['start']<seconds and -80<=t['db']<=12,'音频起点或增益越界')
        f=need(p/'audio'/t['file'])
        check(any(x['codec_type']=='audio' for x in probe(f)['streams']),'音轨无效')
    return rows
def inputs(p):
    yield 'story',[p.parent.parent/'bible/bible.md',p/'script.md',p/'script-breakdown.md']
    yield 'design',[p/'reference-index.md',p/'sound-design.md']
    rows=board(p)
    yield 'shots',[p/'motion-prompts.md',p/'storyboard.json']
    images={need(p/'images'/f) for s in rows for f in s['refs']}
    for f in images:
        check(any(i['codec_type']=='video' for i in probe(f)['streams']),'图片无效 '+f.name)
    yield 'assets',list(images)
    clips=[]
    for s in rows:
        f=need(p/'clips'/(s['id']+'.mp4'))
        v=next((i for i in probe(f)['streams'] if i['codec_type']=='video'),None)
        check(v and float(v['duration'])+.002>=s['seconds'],'视频缺失或过短 '+f.name)
        clips.append(f)
    yield 'clips',clips
    audio=tracks(p,sum(s['seconds'] for s in rows))
    yield 'final',[p/'mix.json']+[p/'audio'/t['file'] for t in audio]
def states(p):
    result={}
    files=[]
    try:
        for name,items in inputs(p):
            files.extend(need(f) for f in items)
            for f in items:
                if f.suffix=='.md':check(f.read_text().strip(),'待填写 '+f.name)
            key=digest(files)
            receipt=p/'reviews'/name/(key+'.json')
            result[name]=(key,read(receipt)['decision'] if receipt.exists() else '待审')
    except (ValueError,OSError,KeyError,TypeError,AttributeError,subprocess.CalledProcessError) as e:
        result[list(STAGES)[len(result)]]=('',str(e))
    for k in STAGES:result.setdefault(k,('','等待前置资料'))
    return result
def gate(p,until):
    for k,(key,state) in states(p).items():
        check(state=='通过',STAGES[k]+' 未通过 · '+state)
        if k==until:return key
def review(p,a):
    for k,(key,state) in states(p).items():
        if k==a.stage:
            check(key and key==a.version,'资料不完整或版本已变，请重新核对')
            check(a.note.strip(),'需写审核意见')
            item=dict(time=stamp(),stage=k,version=key,decision=a.decision,note=a.note)
            save(p/'reviews'/k/(key+'.json'),item)
            save(p/'reviews'/'history'/(item['time']+'.json'),item)
            return
        check(state=='通过','前置阶段未通过 '+STAGES[k])
def package(p):
    key=gate(p,'assets')
    dest=p/'packages'/stamp()
    rows=[]
    for s in board(p):
        rows.append(dict(shot=s['id'],duration=s['seconds'],ratio='16:9',prompt=s['prompt'],
           images=['images/'+f for f in s['refs']],expected='clips/'+s['id']+'.mp4'))
    save(dest/'tasks.json',dict(mode='LOCAL_DRAFT_ONLY',version=key,base='集目录',tasks=rows))
    print('已导出本地任务单，未提交',dest)
def ff(*args):
    subprocess.run(['ffmpeg','-nostdin','-v','error','-xerror','-n',*map(str,args)],check=True)
def tc(t):
    ms=round(t*1000)
    return f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}'
def render(p,preview):
    version=gate(p,'assets' if preview else 'final')
    rows=board(p)
    total=sum(s['seconds'] for s in rows)
    audio=tracks(p,total)
    with TemporaryDirectory(dir=p) as tmp:
        d=Path(tmp)
        cues=[]; lines=[]; time=0
        for j,s in enumerate(rows):
            source=['-loop','1','-framerate','24','-i',p/'images'/s['refs'][0]] if preview else ['-i',p/'clips'/(s['id']+'.mp4')]
            ff(*source,'-vf','fps=24,scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p','-frames:v',round(s['seconds']*24),'-an','-c:v','libx264','-preset','veryfast','-crf','17',d/f'{j}.mp4')
            lines.append(f"file '{j}.mp4'")
            entries=s.get('subtitle_cues',[])
            if s['subtitle']:
                entries=[dict(start=0,end=s['seconds'],text=s['subtitle'])]
            for c in entries:
                cues.append(f"{len(cues)+1}\n{tc(time+c['start'])} --> {tc(time+c['end'])}\n{c['text']}\n\n")
            time+=s['seconds']
        (d/'cut.txt').write_text('\n'.join(lines)+'\n')
        args=['-f','concat','-safe','1','-i',d/'cut.txt']
        graph=[]; maps=['-map','0:v:0','-c:v','copy']
        for n,t in enumerate(audio,1):
            args+=['-i',p/'audio'/t['file']]
            graph.append(f"[{n}:a:0]volume={t['db']}dB,adelay={round(t['start']*1000)}:all=1[a{n}]")
        if audio:
            graph.append(''.join(f'[a{i+1}]' for i in range(len(audio)))+f'amix=inputs={len(audio)}:normalize=0,alimiter=limit=0.95:level=0,apad[m]')
            maps+=['-filter_complex',';'.join(graph),'-map','[m]','-c:a','aac','-b:a','192k']
        if cues:
            (d/'zh.srt').write_text(''.join(cues))
            args+=['-i',d/'zh.srt']
            maps+=['-map',f'{len(audio)+1}:s:0','-c:s','mov_text','-metadata:s:s:0','language=zho','-disposition:s:0','default']
        f=d/('animatic.mp4' if preview else 'film.mp4')
        ff(*args,*maps,'-t',total,'-movflags','+faststart',f)
        v=next(i for i in probe(f)['streams'] if i['codec_type']=='video')
        check(int(v['nb_frames'])==round(total*24),'输出帧数不符，请检查源镜头')
        check(gate(p,'assets' if preview else 'final')==version,'制作中输入发生变化')
        dest=p/('previews' if preview else 'exports')/stamp()
        dest.mkdir()
        for item in [f,d/'zh.srt']:
            if item.exists():shutil.move(item,dest/item.name)
        save(dest/'timeline.json',dict(source=version,shots=rows,mix=audio,mode='preview' if preview else 'cut'))
        print('本地合成完成，待观看验收',dest/f.name)
def status(p):
    previous=True; cards=''
    snapshot=states(p)
    save(p/'status.json',dict(episode=p.name,stages=snapshot,next_stage=next((k for k,v in snapshot.items() if v[1]!='通过'),'观看验收')))
    for i,(k,(key,state)) in enumerate(snapshot.items(),1):
        passed=previous and state=='通过'
        label=state if previous else '等前一步通过'
        print(k,STAGES[k],label,key)
        cards+=f'<section class="{"ok" if passed else ""}"><small>0{i} / {k.upper()}</small><h2>{STAGES[k]}</h2>{escape(label)}</section>'
        previous=passed
    links=''
    for pattern in ['script.md','reference-index.md','storyboard.json','packages/*/tasks.json','previews/*/animatic.mp4','exports/*/film.mp4']:
        f=next(iter(sorted(p.glob(pattern),reverse=True)),None)
        if f:links+=f'<a href="{f.relative_to(p)}">{f.name} ↗</a>'
    (p/'看板.html').write_text(f"""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><title>片场进度</title>
<style>body{{background:#101b23;color:#fff;font:16px system-ui;margin:7vw;max-width:1100px}}header,small{{letter-spacing:2px;color:#ffbc70}}h1{{font-size:clamp(32px,5vw,70px);margin:18px 0}}main{{display:grid;grid-template-columns:repeat(auto-fit,minmax(226px,1fr));gap:14px;margin:38px 0}}section{{padding:24px;background:#1d2e3b;border-radius:12px;color:#ffbc70}}h2{{color:white;font-size:21px}}.ok,.ok small{{color:#6ce5c6}}a{{display:inline-block;margin:8px 20px 8px 0;color:#8be0fb}}p{{color:#b2c4d0;line-height:1.7}}</style>
<header>FILM FACTORY　 /　 LOCAL</header><h1>{escape(ROOT.name)}　{escape(p.name)}</h1>
<p>本地验证 · 无付费提交入口　 /　 {datetime.datetime.now():%Y-%m-%d %H:%M}</p>
<main>{cards}</main>{links}<p>链接指向最近一次产物，修改素材后请重新审核、导出。运行 status 刷新本页。<br>后期成片一栏表示合成输入的审核状态，最终视频需另行观看验收。</p>""")
def main():
    cli=argparse.ArgumentParser(description='Film Factory · 本地制作工具')
    cli.add_argument('-e','--episode')

    sub=cli.add_subparsers(dest='action',required=True)
    sub.add_parser('new').add_argument('idea')
    for cmd in ['inspect','status','package','preview','assemble','doctor']:sub.add_parser(cmd)
    r=sub.add_parser('review')
    r.add_argument('stage',choices=STAGES)
    r.add_argument('version')
    r.add_argument('decision',choices=['通过','退回'])
    r.add_argument('note')
    sub.add_parser('feedback').add_argument('note')
    a=cli.parse_args()
    if a.action=='doctor':
        for t in ['python3','ffmpeg','ffprobe','dreamina-canvas']:
            print(t,shutil.which(t) or '未安装')
        print('离线模式 · 不读取任何凭证');return
    check((ROOT/'project.json').is_file(),'请在独立作品目录运行本地 film.py')
    for f in ROOT.rglob('*'):
        check(not f.is_symlink(),'拒绝跨目录链接 '+str(f))
    meta=read(ROOT/'project.json')
    check(meta['name']==ROOT.name,'当前文件夹名与 project.json 不符')
    a.episode=safe(a.episode or meta['default_episode'])
    check(re.fullmatch(r'S[0-9]{2,3}E[0-9]{2,4}',a.episode),'集号使用 S01E01 格式')
    p=ROOT/'episodes'/a.episode
    if a.action=='new':make(p,a.idea)
    check((p/'script.md').exists(),'找不到该集，先 new')
    if a.action=='review':review(p,a)
    if a.action=='feedback':
        with (ROOT/'evolution/signals.jsonl').open('a') as f:
            print(json.dumps(dict(date=stamp(),project=meta["name"],episode=a.episode,note=a.note),ensure_ascii=False),file=f)
    if a.action=='package':package(p)
    if a.action in ['preview','assemble']:render(p,a.action=='preview')
    if a.action=='inspect':
        for k,(key,state) in states(p).items():
            print(k,STAGES[k],state,key)
            if state!='通过':break
        return
    status(p)
if __name__=='__main__':
    try: main()
    except (OSError,ValueError,KeyError,TypeError,AttributeError,subprocess.CalledProcessError) as e:sys.exit('停止 · '+str(e))
