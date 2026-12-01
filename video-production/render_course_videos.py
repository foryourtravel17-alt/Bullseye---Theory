#!/usr/bin/env python3
"""Free local renderer for Bullseye Theory instructor-style lesson videos."""
from __future__ import annotations
import argparse, json, math, re, shutil, subprocess, sys
from pathlib import Path
from typing import Any
from PIL import Image, ImageDraw, ImageFont
ROOT=Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST=ROOT/"video-production"/"lessons.json"
DEFAULT_AUDIO=ROOT/"video-production"/"voiceovers"
DEFAULT_MEDIA=ROOT/"video-production"/"approved-media"
WIDTH,HEIGHT=1920,1080
MAX_DURATION_SECONDS=300
MAX_FILE_SIZE_BYTES=50*1024*1024
ESTIMATED_MINIMUM_WORDS_PER_MINUTE=110
BG,PANEL,GRID="#050709","#0B1515","#142B27"
LIME,GOLD,WHITE,MUTED="#A8FF61","#E4B957","#F3F7F5","#9AAEA7"
def run(command:list[str],input_text:str|None=None)->subprocess.CompletedProcess[str]:
    result=subprocess.run(command,input=input_text,text=True,capture_output=True,check=False)
    if result.returncode:
        detail=(result.stderr or result.stdout or "No diagnostic output")[-5000:]
        raise RuntimeError(f"Command failed ({result.returncode}): {' '.join(command)}\\n{detail}")
    return result
def require_binary(name:str)->str:
    found=shutil.which(name)
    if not found: raise RuntimeError(f"Required tool '{name}' is missing. Install ffmpeg and espeak-ng or supply a voiceover.")
    return found
def font(size:int,bold:bool=False):
    names=["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
           "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"]
    for name in names:
        if Path(name).exists(): return ImageFont.truetype(name,size=size)
    return ImageFont.load_default()
def wrap_lines(draw,text:str,face,max_width:int)->list[str]:
    lines=[]; current=""
    for word in text.split():
        trial=f"{current} {word}".strip()
        if draw.textbbox((0,0),trial,font=face)[2]<=max_width: current=trial
        else:
            if current: lines.append(current)
            current=word
    if current: lines.append(current)
    return lines
def draw_chart(draw,box,lesson_no:int,scene_no:int)->None:
    x1,y1,x2,y2=box
    draw.rounded_rectangle(box,radius=22,fill=PANEL,outline="#28463D",width=2)
    for x in range(x1+34,x2-20,70): draw.line((x,y1+28,x,y2-35),fill=GRID,width=1)
    for y in range(y1+34,y2-20,55): draw.line((x1+24,y,x2-24,y),fill=GRID,width=1)
    values=[.70,.62,.66,.51,.57,.43,.48,.34,.39,.26,.31,.19]
    shift=((lesson_no*3+scene_no)%5)*.025; points=[]; inner_w=x2-x1-90; inner_h=y2-y1-110
    for i,value in enumerate(values):
        xx=x1+45+int(inner_w*i/(len(values)-1)); adjusted=max(.12,min(.86,value+shift*math.sin(i*1.3)))
        yy=y1+55+int(inner_h*adjusted); points.append((xx,yy))
    draw.line(points,fill=LIME,width=7,joint="curve")
    for px,py in points[::3]: draw.ellipse((px-7,py-7,px+7,py+7),fill=GOLD)
    draw.text((x1+30,y2-62),"ILLUSTRATIVE PRICE PATH",font=font(17,True),fill=MUTED)
def render_slide(lesson:dict[str,Any],scene:dict[str,str],scene_index:int,output:Path,has_footage:bool)->None:
    image=Image.new("RGB",(WIDTH,HEIGHT),BG); draw=ImageDraw.Draw(image)
    for x in range(0,WIDTH,80): draw.line((x,0,x,HEIGHT),fill="#0B1716",width=1)
    for y in range(0,HEIGHT,80): draw.line((0,y,WIDTH,y),fill="#0B1716",width=1)
    draw.rectangle((0,0,WIDTH,9),fill=LIME)
    draw.text((100,64),"BULLSEYE THEORY",font=font(24,True),fill=WHITE)
    draw.text((430,71),"LEARN  |  TRADE  |  GROW",font=font(15,True),fill=GOLD)
    draw.text((1570,72),f"LESSON {lesson['number']:02d}  /  {scene_index:02d}",font=font(17,True),fill=LIME)
    title_font=font(58,True); ty=210
    for line in wrap_lines(draw,scene["title"],title_font,1050)[:2]:
        draw.text((105,ty),line,font=title_font,fill=WHITE); ty+=76
    draw.rounded_rectangle((105,ty+8,250,ty+17),radius=5,fill=LIME)
    body_font=font(30); y=ty+70
    sentences=[s.strip() for s in re.split(r"(?<=[.!?])\s+",scene["narration"].strip()) if s.strip()]
    bullets=scene.get("key_points") or sentences[:4]
    for bullet in bullets[:4]:
        lines=wrap_lines(draw,str(bullet),body_font,970)
        if len(lines)>2: lines=lines[:2]; lines[-1]=lines[-1].rstrip(" .,;:")+"…"
        draw.ellipse((112,y+10,126,y+24),fill=GOLD)
        for line in lines: draw.text((155,y),line,font=body_font,fill="#D7E2DD"); y+=39
        y+=18
    chart_box=(1190,260,1815,800)
    if has_footage:
        draw.rounded_rectangle(chart_box,radius=22,fill="#07100F",outline="#355B4B",width=3)
        draw.text((1250,470),"APPROVED SOURCE CLIP",font=font(25,True),fill=LIME)
        draw.text((1250,525),"Rights metadata checked",font=font(19),fill=MUTED)
    else: draw_chart(draw,chart_box,int(lesson["number"]),scene_index)
    draw.text((105,960),lesson["title"].upper(),font=font(17,True),fill=MUTED)
    draw.text((1390,960),"EDUCATIONAL EXAMPLE • NOT A TRADE SIGNAL",font=font(15,True),fill=GOLD)
    draw.rectangle((105,1010,1815,1012),fill="#29463D")
    draw.text((105,1025),"BULLSEYE THEORY / INSTRUCTOR SERIES",font=font(14,True),fill=MUTED)
    image.save(output,format="PNG",optimize=True)
def validate_licensed_media(media_path:Path):
    if not media_path.exists(): return None
    metadata_path=media_path.with_suffix(".license.json")
    if not metadata_path.exists(): raise RuntimeError(f"{media_path.name} supplied without {metadata_path.name}; add rights metadata first.")
    metadata=json.loads(metadata_path.read_text(encoding="utf-8"))
    required=("rights_holder","source_url","license_name","permission_reference")
    missing=[key for key in required if not str(metadata.get(key,"")).strip()]
    if metadata.get("redistribution_allowed") is not True or missing:
        raise RuntimeError(f"{media_path.name} blocked: redistribution_allowed must be true; missing {', '.join(missing)}.")
    return metadata
def find_voiceover(audio_dir:Path,lesson_id:str):
    for suffix in (".wav",".mp3",".m4a"):
        path=audio_dir/f"{lesson_id}{suffix}"
        if path.exists(): return path
    return None
def synthesize_narration(text:str,destination:Path,voice:str)->None:
    executable=shutil.which("espeak-ng") or shutil.which("espeak")
    if not executable: raise RuntimeError("No voiceover supplied and espeak-ng is unavailable. Install it or add voiceovers/lesson-NN.wav.")
    command=[executable,"-v",voice,"-s","132","-p","48","-a","175","-w",str(destination),"--stdin"]
    try: run(command,input_text=text)
    except subprocess.CalledProcessError:
        if voice=="en-us": raise
        print(f"Voice '{voice}' unavailable; using en-us fallback.",file=sys.stderr)
        run([executable,"-v","en-us","-s","148","-p","48","-a","175","-w",str(destination),"--stdin"],input_text=text)
def probe_duration(path:Path)->float:
    result=run([require_binary("ffprobe"),"-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(path)])
    return float(result.stdout.strip())
def srt_time(seconds:float)->str:
    ms=max(0,int(seconds*1000)); hours,rest=divmod(ms,3600000); minutes,rest=divmod(rest,60000); secs,millis=divmod(rest,1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"
def make_subtitles(scenes,duration:float,destination:Path)->None:
    chunks=[]
    for scene in scenes:
        words=scene["narration"].split()
        for start in range(0,len(words),11):
            part=words[start:start+11]; chunks.append((" ".join(part),len(part)))
    total=sum(weight for _,weight in chunks) or 1; cursor=0.0; entries=[]
    for index,(caption,weight) in enumerate(chunks,start=1):
        span=duration*weight/total; end=duration if index==len(chunks) else cursor+span
        entries.append(f"{index}\n{srt_time(cursor)} --> {srt_time(end)}\n{caption}\n"); cursor=end
    destination.write_text("\n".join(entries),encoding="utf-8")
def render_lesson(lesson:dict[str,Any],args:argparse.Namespace):
    ffmpeg=require_binary("ffmpeg"); lesson_id=lesson["id"]; output_dir=args.output.resolve()
    work_dir=output_dir/f".{lesson_id}-work"; work_dir.mkdir(parents=True,exist_ok=True); output_dir.mkdir(parents=True,exist_ok=True)
    media_path=args.media_dir/f"{lesson_id}.mp4"; license_info=validate_licensed_media(media_path); has_footage=license_info is not None
    scenes=lesson["scenes"]; slides=[]
    for index,scene in enumerate(scenes,start=1):
        slide=work_dir/f"scene-{index:02d}.png"; render_slide(lesson,scene,index,slide,has_footage); slides.append(slide)
    voiceover=find_voiceover(args.audio_dir,lesson_id)
    if voiceover: narration=voiceover; audio_kind="supplied voiceover"
    else:
        narration=work_dir/"narration.wav"; synthesize_narration(" ".join(s["narration"] for s in scenes),narration,args.voice)
        audio_kind=f"local eSpeak NG draft narration ({args.voice})"
    duration=probe_duration(narration)
    if duration<10: raise RuntimeError(f"{lesson_id}: narration is unexpectedly short ({duration:.1f}s).")
    if duration>MAX_DURATION_SECONDS: raise RuntimeError(f"{lesson_id}: narration is {duration:.1f}s; maximum allowed is {MAX_DURATION_SECONDS}s.")
    subtitles=output_dir/f"{lesson_id}.srt"; make_subtitles(scenes,duration,subtitles)
    weights=[max(1,len(s["narration"].split())) for s in scenes]; total=sum(weights)
    concat_file=work_dir/"slides.ffconcat"; lines=["ffconcat version 1.0"]
    for slide,weight in zip(slides,weights): lines.extend([f"file '{slide.as_posix()}'",f"duration {duration*weight/total:.4f}"])
    lines.append(f"file '{slides[-1].as_posix()}'"); concat_file.write_text("\n".join(lines)+"\n",encoding="utf-8")
    video_path=output_dir/f"{lesson_id}.mp4"
    sub_filter=(f"subtitles='{subtitles.as_posix()}':force_style='FontName=DejaVu Sans,FontSize=22,"
                "PrimaryColour=&H00FFFFFF,OutlineColour=&H00101010,BorderStyle=1,Outline=2,Shadow=0,Alignment=2,MarginV=48'")
    if has_footage:
        command=[ffmpeg,"-y","-f","concat","-safe","0","-i",str(concat_file),"-i",str(narration),"-stream_loop","-1","-i",str(media_path),
          "-filter_complex","[2:v]scale=600:338:force_original_aspect_ratio=decrease,pad=600:338:(ow-iw)/2:(oh-ih)/2:black[clip];"
          f"[0:v][clip]overlay=W-w-95:H-h-145:shortest=1,{sub_filter}[v]","-map","[v]","-map","1:a:0",
          "-c:v","libx264","-preset","medium","-b:v","1000k","-maxrate","1200k","-bufsize","2400k","-pix_fmt","yuv420p","-r","30","-c:a","aac","-b:a","96k","-shortest","-movflags","+faststart",str(video_path)]
    else:
        command=[ffmpeg,"-y","-f","concat","-safe","0","-i",str(concat_file),"-i",str(narration),
          "-vf",f"fps=30,scale=1920:1080,format=yuv420p,{sub_filter}","-map","0:v:0","-map","1:a:0",
          "-c:v","libx264","-preset","medium","-b:v","1000k","-maxrate","1200k","-bufsize","2400k","-pix_fmt","yuv420p","-c:a","aac","-b:a","96k","-shortest","-movflags","+faststart",str(video_path)]
    run(command)
    probe=run([require_binary("ffprobe"),"-v","error","-show_entries","stream=codec_type,width,height","-of","json",str(video_path)])
    streams=json.loads(probe.stdout).get("streams",[]); v=next((s for s in streams if s.get("codec_type")=="video"),None); a=next((s for s in streams if s.get("codec_type")=="audio"),None)
    rendered_duration=probe_duration(video_path)
    if not v or not a or v.get("width")!=WIDTH or v.get("height")!=HEIGHT: raise RuntimeError(f"{lesson_id}: MP4 failed video/audio/resolution validation.")
    if rendered_duration>MAX_DURATION_SECONDS: raise RuntimeError(f"{lesson_id}: rendered video is {rendered_duration:.1f}s; maximum allowed is {MAX_DURATION_SECONDS}s.")
    file_size=video_path.stat().st_size
    if file_size>MAX_FILE_SIZE_BYTES: raise RuntimeError(f"{lesson_id}: MP4 is {file_size/1024/1024:.1f} MB; private free-tier upload limit is 50 MB.")
    thumbnail=output_dir/f"{lesson_id}-thumbnail.jpg"; Image.open(slides[0]).convert("RGB").save(thumbnail,quality=88,optimize=True)
    result={"id":lesson_id,"title":lesson["title"],"video":video_path.name,"subtitles":subtitles.name,"thumbnail":thumbnail.name,
      "duration_seconds":round(rendered_duration,2),"file_size_bytes":file_size,"audio_source":audio_kind,"licensed_footage_used":has_footage,"rights_metadata":license_info}
    shutil.rmtree(work_dir,ignore_errors=True); return result
def validate_manifest(data:dict[str,Any])->None:
    lessons=data.get("lessons")
    if not isinstance(lessons,list) or len(lessons)!=11: raise ValueError("Manifest must contain exactly 11 lessons.")
    ids=set()
    for lesson in lessons:
        lesson_id=lesson.get("id","")
        if lesson_id in ids or not re.fullmatch(r"lesson-(0[1-9]|1[01])",lesson_id): raise ValueError(f"Invalid or duplicate lesson id: {lesson_id}")
        ids.add(lesson_id); scenes=lesson.get("scenes")
        if not isinstance(scenes,list) or len(scenes)<4: raise ValueError(f"{lesson_id} needs at least four scenes.")
        total_words=sum(len(str(scene.get("narration","")).split()) for scene in scenes)
        estimated_seconds=total_words/ESTIMATED_MINIMUM_WORDS_PER_MINUTE*60
        if estimated_seconds>MAX_DURATION_SECONDS: raise ValueError(f"{lesson_id} is estimated at {estimated_seconds:.0f}s using a conservative 110 wpm; maximum is {MAX_DURATION_SECONDS}s.")
        for scene in scenes:
            if not scene.get("title","").strip() or len(scene.get("narration","").split())<20: raise ValueError(f"{lesson_id} contains an incomplete scene.")
            points=scene.get("key_points",[])
            if points and (not isinstance(points,list) or len(points)>4 or any(not isinstance(point,str) or not point.strip() or len(point)>110 for point in points)):
                raise ValueError(f"{lesson_id} contains invalid slide key_points.")
            if re.search(r"\b(guaranteed profits?|sure[- ]shot|easy money|risk[- ]free)\b",scene["narration"],re.I): raise ValueError(f"{lesson_id} contains prohibited marketing language.")
def main()->int:
    parser=argparse.ArgumentParser(description="Render all 11 Bullseye Theory instructor videos.")
    parser.add_argument("--manifest",type=Path,default=DEFAULT_MANIFEST); parser.add_argument("--output",type=Path,default=ROOT/"dist"/"course-videos")
    parser.add_argument("--audio-dir",type=Path,default=DEFAULT_AUDIO); parser.add_argument("--media-dir",type=Path,default=DEFAULT_MEDIA)
    parser.add_argument("--voice",default="en-in",help="eSpeak NG voice; falls back to en-us if unavailable.")
    parser.add_argument("--lessons",default="all",help="all, or comma-separated ids such as lesson-01,lesson-02")
    parser.add_argument("--dry-run",action="store_true"); args=parser.parse_args()
    data=json.loads(args.manifest.read_text(encoding="utf-8")); validate_manifest(data)
    selected=data["lessons"] if args.lessons=="all" else [x for x in data["lessons"] if x["id"] in {v.strip() for v in args.lessons.split(",")}]
    if not selected: raise ValueError("No matching lessons selected.")
    if args.dry_run:
        for lesson in selected: print(f"READY {lesson['id']}: {lesson['title']} ({len(lesson['scenes'])} scenes)")
        print(f"Manifest valid: {len(selected)} selected lesson(s), 11 total."); return 0
    results=[render_lesson(lesson,args) for lesson in selected]; index_path=args.output.resolve()/"course-video-index.json"
    index_path.write_text(json.dumps({"course":data.get("course"),"videos":results},indent=2),encoding="utf-8")
    print(json.dumps({"rendered":len(results),"index":str(index_path),"videos":results},indent=2)); return 0
if __name__=="__main__":
    try: raise SystemExit(main())
    except (RuntimeError,ValueError,subprocess.CalledProcessError) as exc:
        print(f"VIDEO PIPELINE ERROR: {exc}",file=sys.stderr); raise SystemExit(1)
