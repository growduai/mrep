#!/usr/bin/env python3
"""Local, visibly labelled preview. No remote voice calls or publishing."""
import functools
import hashlib
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FPS = 24
MINT, GOLD, WHITE, MUTED = '#59e4c0', '#ffb76b', '#f0f7ff', '#adc4d7'


@functools.lru_cache(None)
def font(size):
    return ImageFont.truetype('/System/Library/Fonts/STHeiti Medium.ttc', size)


def frame(shot, previous, progress, number, fraction, logo, brand):
    im = Image.new('RGB', (1280, 720), '#0c1a2a')
    d = ImageDraw.Draw(im)

    def text(x, y, value, size, color=WHITE, anchor='lm'):
        d.text((x, y), str(value), font=font(size), fill=color, anchor=anchor)

    im.paste(logo, (60, 30), logo)
    text(128, 58, brand[:18] + '   /   系统实验室', 24, MINT)
    text(1214, 58, '人物配音   ·   样片', 21, MUTED, 'rm')
    text(62, 137, shot['title'], 44)
    text(1216, 137, f'{number:02d}   /   {shot["count"]:02d}', 24, MINT, 'rm')
    d.rounded_rectangle((60, 198, 865, 565), 24, '#152b42')
    text(98, 248, '共享地址空间' if shot['inputs']['shared'] else '私有映射   /   写时复制', 27)
    text(824, 248, '橙色表示写入', 20, GOLD, 'rm')
    count = shot['inputs']['writes']
    start = previous['inputs']['writes'] if previous and previous['inputs']['shared']==shot['inputs']['shared'] else 0
    if start > count:
        start = 0
    written = start + (count-start)*min(1,progress*2)
    for i in range(6):
        x = 98+124*i
        t = min(1,max(0,written-i))
        t = t*t*(3-2*t)
        if t and shot['copies']:
            y = round(307+127*t)
            d.line((x+52,365,x+52,y+10), fill=GOLD, width=3)
            d.rounded_rectangle((x,y,x+104,y+75),13,GOLD)
            text(x+52,y+38,'副本',23,'#102336','mm')
        color = GOLD if t and not shot['copies'] else '#35689e'
        d.rounded_rectangle((x,307,x+104,382),13,color)
        text(x+52,345,'P'+str(i),26,'#102336' if color==GOLD else WHITE,'mm')
    if not shot['copies']:
        text(98,466,'直接修改原页' if count else '尚未写入',25,MUTED)
    for k,(name,value) in enumerate([('物理页总数',shot['total']),('父任务可见的修改',shot['visible'])]):
        y=198+k*192
        d.rounded_rectangle((890,y,1220,y+175),24,'#152b42')
        text(922,y+44,name,23,MUTED)
        remaining = count-math.ceil(written)
        text(922,y+112,value-(remaining if (k==0)==bool(shot['copies']) else 0),57,MINT)
        text(1185,y+119,'页' if k==0 else '次',23,WHITE,'rm')
    text(640,632,shot['text'],32,WHITE,'mm')
    d.rectangle((60,687,1220,690),fill='#28435c')
    d.rectangle((60,687,60+1160*fraction,690),fill=MINT)
    return im


def duration(path):
    return float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration',
                                          '-of','csv=p=0',path]))


def stamp(t):
    ms=round(t*1000)
    return f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}'


def ff(*args):
    subprocess.run(['ffmpeg','-v','error','-y',*args],check=True)


def render(req,tmp):
    if req['operation']!='experiment.narrated':
        raise ValueError('未知操作')
    paths=[Path('in')/n for n in ('scene.json','identity-logo','identity-intro','identity-outro')]
    speech=req['options']['speech']
    lines=speech['lines']
    if not 1<=len(lines)<=20 or not speech['voice_id']:
        raise ValueError('人物配音与演示步骤不一致')
    voices=[Path('in')/f'voice-{i}.mp3' for i in range(len(lines))]
    paths.extend(voices)
    if [a['path'] for a in req['inputs']] != [str(p) for p in paths] or req['output_dir']!='out':
        raise ValueError('输入不符合样片约定')
    for path,item in zip(paths,req['inputs']):
        if hashlib.sha256(path.read_bytes()).hexdigest()!=item['sha256']:
            raise ValueError('实验或品牌素材已改变')
    source,icon,intro,outro=paths[:4]
    shots=json.loads(subprocess.check_output(['node',Path(__file__).with_name('plan.mjs'),source]))
    if [s['text'] for s in shots]!=lines:
        raise ValueError('配音稿与分镜不一致')
    logo=Image.open(icon).convert('RGBA')
    logo.thumbnail((56,56))
    out=Path('out')
    out.mkdir(exist_ok=True)
    offset=duration(intro)
    total=0
    audio=bytearray()
    for i,shot in enumerate(shots):
        shot['count']=len(shots)
        voice=voices[i]
        pcm=subprocess.check_output(['ffmpeg','-v','error','-i',voice,'-ar','48000','-ac','1','-f','s16le','-'])
        if len(pcm)<4800:
            raise ValueError('人物音频无法解码')
        frames=math.ceil(len(pcm)/4000)+7
        audio.extend(pcm.ljust(frames*4000,b'\0'))
        shot.update(start=offset+total/FPS,end=offset+(total+frames)/FPS,frames=frames)
        total+=frames
    (tmp/"audio.raw").write_bytes(audio)
    ff('-f','s16le','-ar','48000','-ac','1','-i',tmp/'audio.raw','out/voice.wav')
    cmd=['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1280x720',
         '-r',str(FPS),'-i','-','-i','out/voice.wav','-c:v','libx264','-preset','veryfast',
         '-pix_fmt','yuv420p','-c:a','pcm_s16le',tmp/'main.mkv']
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        n=0
        for i,shot in enumerate(shots):
            for j in range(shot['frames']):
                im=frame(shot,shots[i-1] if i else None,j/shot['frames'],i+1,n/total,logo,req['options']['brand'])
                proc.stdin.write(im.tobytes())
                n+=1
        proc.stdin.close()
        if proc.wait():
            raise ValueError('逐帧渲染失败')
    filters=[]
    for i in range(3):
        filters.append(f'[{i}:v]scale=1280:720,setsar=1,fps=24,format=yuv420p,setpts=PTS-STARTPTS[v{i}]')
        filters.append(f'[{i}:a]aresample=48000,aformat=channel_layouts=stereo,asetpts=PTS-STARTPTS[a{i}]')
    filters.append('[v0][a0][v1][a1][v2][a2]concat=n=3:v=1:a=1[v][a]')
    ff('-i',intro,'-i',tmp/'main.mkv','-i',outro,'-filter_complex',';'.join(filters),
       '-map','[v]','-map','[a]','-c:v','libx264','-preset','veryfast','-crf','17',
       '-c:a','aac','-movflags','+faststart','out/experiment.mp4')
    (out/'timeline.json').write_text(json.dumps(dict(source=req['options'],voice=speech['voice_id'],shots=shots),ensure_ascii=False,indent=2))
    (out/'subtitles.srt').write_text(''.join(f"{i}\n{stamp(s['start'])} --> {stamp(s['end'])}\n{s['text']}\n\n" for i,s in enumerate(shots,1)))
    return [dict(kind=k,path='out/'+f,sha256=hashlib.sha256((out/f).read_bytes()).hexdigest()) for f,k in
            [('experiment.mp4','video'),('timeline.json','storyboard'),('subtitles.srt','subtitle'),('voice.wav','audio')]]


if __name__=='__main__':
    req=json.load(sys.stdin)
    response=dict(protocol=1,request_id=req['request_id'])
    try:
        with tempfile.TemporaryDirectory() as directory:
            response.update(ok=True,artifacts=render(req,Path(directory)))
    except Exception as exc:
        response.update(ok=False,artifacts=[],error=dict(code='render_error',message=str(exc)[:400]))
    print(json.dumps(response))
