import type { Annotation, ReviewEvidence } from './types';
import { annotatedSegments } from './annotations';
import {evidenceSegments} from './review';

export function Annotated({id,text,annotations,onEdit,offset=0,evidence=[]}:{id:string;text:string;annotations:Annotation[];onEdit:(a:Annotation)=>void;offset?:number;evidence?:ReviewEvidence[]}){
  return <span data-text-id={id} data-text-start={offset}>{annotatedSegments(id,text,annotations,offset).map(part=>{
    const highlighted=evidenceSegments(part.text,part.start+offset,evidence).map(piece=>piece.evidence===undefined?piece.text:<span key={piece.start} className="review-evidence" data-review-evidence data-review-start={piece.start} title="Dẫn chứng chữa bài">{piece.text}</span>);
    const content=part.note?<span className="note-anchor" title={part.note.note||'Note'} onClick={e=>{e.stopPropagation();onEdit(part.note!);}}>{highlighted}</span>:highlighted;
    return part.color?<mark key={part.start} className={'highlight-color-'+part.color}>{content}</mark>:<span key={part.start}>{content}</span>;
  })}</span>;
}
