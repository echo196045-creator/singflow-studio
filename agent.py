"""Agent entry point. On success stdout is one JSON object."""
import argparse,json,shutil,sys,secrets
from pathlib import Path
import studio
from singflow import decode

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video",type=Path)
    parser.add_argument("--song",required=True)
    parser.add_argument("--artist",default="")
    parser.add_argument("--notes",default="",help="One note per line; literal backslash-n also accepted")
    parser.add_argument("--style",choices=["piano","nylon"],default="piano")
    parser.add_argument("--lang",choices=["zh","yue","en","auto","off"],default="auto")
    parser.add_argument("--voice",type=int,default=100)
    parser.add_argument("--band",type=int,default=100)
    parser.add_argument("--online",action="store_true",help="Allow score lookup using the song title")
    parser.add_argument("--score-url",default="")
    args=parser.parse_args()
    if args.score_url and not args.online:parser.error("Add --online to allow fetching a chart")
    if args.online and args.lang=="off":parser.error("Lyrics are needed for matching")
    if not all(0<=n<=150 for n in (args.voice,args.band)):parser.error("Gain range: 0..150")
    if args.video.suffix.lower() not in (".mov",".mp4") or not args.video.is_file():parser.error("Specify a local MP4 or MOV")
    if args.video.stat().st_size>150*1024**2:parser.error("Max 150 MiB")
    if args.lang!="off":
        from transcribe import recognize,MODEL
        if not (MODEL/"model.int8.onnx").is_file():parser.error("Run python fetch_model.py or use --lang off")
    p=studio.ROOT/secrets.token_hex(8)
    p.mkdir()
    shutil.copyfile(args.video,p/"input.mp4")
    d=studio.prepare(p," · ".join(filter(None,[args.song,args.artist])))
    d.update(song=args.song,author=args.artist,notes=args.notes.replace("\\n","\n"),style=args.style,voice=args.voice,band=args.band)
    warning=""
    if args.lang!="off":
        d["lyrics"]=recognize(p/"voice.wav",args.lang)
        if not d["lyrics"]:warning="No lyrics recognized"
    if args.online:
        from scores import suggest
        try:
            result=suggest(dict(song=args.song,artist=args.artist,url=args.score_url,lyrics=d["lyrics"]),decode(p/"voice.wav"))
            if result["score"]["matched"]<65:raise ValueError("Lyric match below 65%")
            d.update(result)
        except (ValueError,OSError) as exc:
            warning=str(exc)
            d["scoreHint"]=warning
    d=studio.update(p,d)
    studio.export(p,d)
    print(json.dumps(dict(video=str(p/"result.mp4"),cover=str(p/"cover.jpg"),project=str(p/"project.json"),
        duration=d["seconds"],lyrics=len(d["lyrics"]),score=d.get("score"),warning=warning)))

if __name__=="__main__":
    main()
