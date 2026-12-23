import { useEffect, useState, useLayoutEffect, useRef } from "react";
import { Annotated } from "./Annotated";
import type { Annotation, SourceImage, Question, Group } from "./types";

export function VolFigure({figure, heading}: {figure:NonNullable<Group["figure"]>;heading:string}) {
  const [large, setLarge] = useState(false);
  const [ratio, setRatio] = useState(1.414);
  return <figure className="vol-figure">
    <button type="button" className="text-button" aria-pressed={large}
      onClick={()=>setLarge(!large)}>{large ? "Reset zoom" : "Zoom diagram"}</button>
    <div className="figure-scroll">
      <div style={{width:large ? "150%" : "100%", aspectRatio:String(100/(ratio*(figure.bottom-figure.top)))}}>
        <img src={figure.url} alt={"Diagram for " + heading}
          onLoad={({currentTarget:img})=>setRatio(img.naturalHeight/img.naturalWidth)}
          style={{transform:"translateY(-"+figure.top+"%)"}} />
      </div>
    </div>
  </figure>;
}

// Position and size in ten-thousandths of the page, independent of display zoom.
type Line = [number, number, number, number, string];
type Props = {
  page: SourceImage;
  anchor: string;
  alt: string;
  annotations: Annotation[];
  onEdit: (annotation: Annotation) => void;
  fields?: {
    questions: Question[];
    answers: Record<string,string>;
    editable: boolean;
    onAnswer: (n:number, value:string) => void;
    onFocus: (n:number) => void;
  };
};

export function VolPage({page, anchor, alt, annotations, onEdit, fields}: Props) {
  const [lines, setLines] = useState<Line[]>([]);
  const frame = useRef<HTMLDivElement>(null);
  const url = page.textLayer?.url;
  useEffect(() => {
    if (!url || !/^\/library-assets\/vol-lines-[a-f0-9]{24}\.json$/.test(url)) return;
    const controller = new AbortController();
    fetch(url, {signal:controller.signal})
      .then(response => response.ok ? response.json() : [])
      .then(data => {
        if (Array.isArray(data) && !controller.signal.aborted) setLines(data);
      })
      .catch(() => {}); // The original scan stays usable without OCR.
    return () => controller.abort();
  }, [url]);

  useLayoutEffect(() => {
    const root = frame.current;
    if (!root || !lines.length) return;
    const fit = () => {
      const boxes = Array.from(root.querySelectorAll<HTMLElement>(".vol-line"));
      const scales = boxes.map(box => box.clientWidth / (box.firstElementChild?.scrollWidth || 1));
      boxes.forEach((box, i) => box.style.setProperty("--fit", String(scales[i])));
    };
    const observer = new ResizeObserver(fit);
    observer.observe(root);
    fit();
    return () => observer.disconnect();
  }, [lines]);

  return <div ref={frame} className="vol-page" data-source-page={page.page}>
    <img src={page.url} alt={alt} draggable={false} />
    <div className="vol-text-layer">
      {lines.map(([x,y,w,h,text],index) =>
        <span className="vol-line" key={index}
          style={{left:x/100+"%",top:y/100+"%",width:w/100+"%",height:h/100+"%"}}>
          <span><Annotated id={anchor+"-"+page.page+"-"+index} text={text}
            annotations={annotations} onEdit={onEdit} /></span>
        </span>)}
    </div>
    {fields?.questions.map(q => {
      if (!q.sourceBox || q.sourcePage !== page.page) return null;
      const [x,y,w,h] = q.sourceBox;
      return <input key={q.number} className="vol-inline" data-inline-answer={q.number}
        style={{left:x/100+"%", top:(y+h/2)/100+"%", width:w/100+"%"}}
        aria-label={"In-place answer " + q.number} disabled={!fields.editable}
        tabIndex={-1} autoComplete="off" spellCheck={false} maxLength={1000}
        value={fields.answers[q.number] || ""}
        onFocus={e => {
          fields.onFocus(q.number);
          const sheet=e.target.closest(".vol-sheet");
          const dock=sheet?.querySelector<HTMLElement>(".vol-answers");
          const row=dock?.querySelector<HTMLElement>(`[data-question="${q.number}"]`);
          if (row && dock) {
            dock.scrollLeft=row.offsetLeft - (dock.clientWidth-row.offsetWidth)/2;
            dock.scrollTop=row.offsetTop - (dock.clientHeight-row.offsetHeight)/2;
          }
        }}
        onChange={e=>fields.onAnswer(q.number,e.target.value)} />;
    })}
  </div>;
}
