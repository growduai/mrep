#!/usr/bin/env python3
"""Local lesson renderer for approved Markdown and a digest-bound editorial plan."""
import functools
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ink = '#10283b'
mint = '#53edc2'
white = '#f2f8f9'
blue = '#a9c9df'


@functools.lru_cache(None)
def font(size):
    return ImageFont.truetype('/System/Library/Fonts/STHeiti Medium.ttc', size)


def slide(series, scene, index, active, caption=''):
    title, command, steps, _ = scene
    image = Image.new('RGB', (1280, 720), ink)
    draw = ImageDraw.Draw(image)

    def line(x, y, text, size, color, width, anchor='lm'):
        while font(size).getlength(text) > width and size > 14:
            size -= 1
        draw.text((x, y), text, color, font(size), anchor=anchor)

    line(76, 63, series, 25, mint, 980)
    line(1204, 63, f'{index+1:02}', 32, blue, 100, 'rm')
    draw.line((76, 105, 1204, 105), '#39546a', 2)
    line(76, 185, title, 61, white, 1128)
    draw.rounded_rectangle((76, 256, 1204, 357), 14, '#081d2b')
    line(109, 305, '›', 51, mint, 40)
    line(158, 305, command, 37, white, 1000)
    for j, step in enumerate(steps):
        x = 76 + j*390
        chosen = j == active
        draw.rounded_rectangle((x, 422, x+348, 533), 18,
                               mint if chosen else '#203f54')
        line(x+174, 477, step, 34, ink if chosen else white, 306, 'mm')
        if j < 2:
            draw.line((x+348, 477, x+390, 477), mint, 3)
    if caption:
        line(640, 630, caption, 37, white, 1150, 'mm')
    return image


def document(text, pages, output):
    # Preserve source verbatim in Markdown. Use rendered teaching diagrams in print.
    sheets = []
    y = 2000
    code = False
    content = text[text.index('# '):]
    diagrams = iter(pages)
    for row in re.split(r'(```mermaid.*?```)', content, flags=re.S):
        diagram = row.startswith('```mermaid')
        for raw in ([''] if diagram else row.splitlines()):
            if raw.startswith('```'):
                code = not code
                continue
            heading = not code and raw.startswith('#')
            size = 38 if heading else 23 if code else 27
            face = font(size)
            value = raw if code else re.sub(r'\[([^]]+)\]\([^)]*\)',r'\1',raw.lstrip('# ').replace('**','').replace('`',''))
            lines = ['']
            for char in value:
                if face.getlength(lines[-1]+char) > 1050:
                    lines.append('')
                lines[-1] += char
            for part in lines:
                h = 632 if diagram else 69 if heading else 20 if not part else 34 if code else 44
                if y+h+(90 if heading else 0)>1620:
                    sheet=Image.new('RGB',(1240,1754),'white')
                    sheets.append(sheet)
                    d=ImageDraw.Draw(sheet)
                    d.text((88,55), pages[0].info['series'], '#08715d', font(23))
                    d.line((88,100,1152,100),'#aecbc7',2)
                    d.text((1100,1660),str(len(sheets)).zfill(2),ink,font(24))
                    y=130
                if diagram:
                    sheet.paste(next(diagrams).resize((1064,598)),(88,y))
                else:
                    if code:
                        d.rectangle((82,y,1158,y+h),'#edf5f8')
                    d.text((94,y+h//2),part,'#05725f' if heading else ink,face,anchor='lm')
                y+=h
    sheets[0].save(output,save_all=True,append_images=sheets[1:],resolution=150,quality=94)


def stamp(seconds):
    minutes, ms = divmod(round(seconds*1000),60000)
    return f'00:{minutes:02}:{ms//1000:02},{ms%1000:03}'


def run(*args):
    subprocess.run(args,check=True,stdout=subprocess.DEVNULL,timeout=70)


def render(req,tmp):
    source=Path(req['inputs'][0]['path']).read_bytes()
    digest=hashlib.sha256(source).hexdigest()
    planfile=Path(__file__).with_name(digest+'.json')
    if not planfile.is_file():
        raise ValueError('当前版本没有配套分镜，请选择已配置的母稿。')
    plan=json.loads(planfile.read_text())
    series=plan['series']
    scenes=plan['scenes']
    out=Path(req['output_dir']).resolve()
    (out/'article.md').write_bytes(source)
    pictures=[slide(series,scenes[i],i,1) for i in (1,3,5)]
    pictures[0].info['series']=series
    pictures[0].save(out/'workflow.png')
    inputs=Path('in')
    profile=req['options']['identity']
    cover=slide(series,scenes[0],0,0)
    for role,size,pos in [('portrait',244,(993,111)),('logo',74,(987,14))]:
        layer=Image.open(inputs/('identity-'+role)).convert('RGBA')
        layer.thumbnail((size,size))
        cover.paste(layer,pos,layer)
    cover.save(out/'cover.png')
    document(source.decode(),pictures,out/'article.pdf')
    board=json.loads((inputs/'storyboard.json').read_text())
    first,last=board['scenes'][0],board['scenes'][-1]
    start,stop,end=first['end'],last['start'],last['end']
    if first['id']!='brand_intro' or last['id']!='brand_outro' or not 0<start<stop<end:
        raise ValueError('分镜缺少可复用的品牌片段')
    board['identity']=profile
    board['inputs']={f['path']:f['sha256'] for f in req['inputs']}
    (out/'storyboard.json').write_text(json.dumps(board,ensure_ascii=False,indent=2))
    (out/'script.md').write_text((inputs/'spoken.txt').read_text())
    captions=[first]+board['subtitles']+[last]
    (out/'subtitles.srt').write_text(''.join(
        f"{i}\n{stamp(row['start'])} --> {stamp(row['end'])}\n{row.get('text',row.get('subtitle'))}\n\n"
        for i,row in enumerate(captions,1)))
    shutil.copyfile(inputs/'narration.mp3',out/'voice.mp3')
    # Reuse the approved picture and its exact recording, with the saved brand clips.
    lengths=[start,stop-start,end-stop]
    filters=[]
    for i,length in enumerate(lengths):
        offset=start if i==1 else 0
        filters.append(f'[{i}:v]trim=start={offset}:duration={length},setpts=PTS-STARTPTS,scale=1920:1080,setsar=1,fps=24,format=yuv420p[v{i}]')
        audio=3 if i==1 else i
        filters.append(f'[{audio}:a]aresample=48000,aformat=channel_layouts=stereo,apad,atrim=duration={length},asetpts=PTS-STARTPTS[a{i}]')
    filters.append('[v0][a0][v1][a1][v2][a2]concat=n=3:v=1:a=1[v][a]')
    run('ffmpeg','-v','error','-y','-i',inputs/'identity-intro','-i',inputs/'original.mp4',
        '-i',inputs/'identity-outro','-i',inputs/'narration.mp3','-filter_complex',';'.join(filters),
        '-map','[v]','-map','[a]','-c:v','libx264','-preset','veryfast','-crf','17',
        '-c:a','aac','-b:a','160k','-movflags','+faststart',out/'lesson.mp4')
    info=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',out/'lesson.mp4']))
    streams={s['codec_type']:float(s['duration']) for s in info['streams']}
    if any(abs(streams[k]-end)>0.2 for k in ('video','audio')):
        raise ValueError('成片音画时长与字幕不一致。')
    kinds={'article.md':'document','article.pdf':'pdf','lesson.mp4':'video','voice.mp3':'audio',
           'cover.png':'cover','workflow.png':'image','script.md':'narration','storyboard.json':'storyboard','subtitles.srt':'subtitle'}
    return [dict(kind=k,path=req['output_dir']+'/'+f,sha256=hashlib.sha256((out/f).read_bytes()).hexdigest()) for f,k in kinds.items()]


if __name__=='__main__':
    req=json.load(sys.stdin)
    response=dict(protocol=1,request_id=req['request_id'])
    try:
        with tempfile.TemporaryDirectory() as folder:
            response.update(ok=True,artifacts=render(req,Path(folder)))
    except Exception as exc:
        response.update(ok=False,artifacts=[],error=dict(code='render_error',message=str(exc)[:400]))
    print(json.dumps(response))
