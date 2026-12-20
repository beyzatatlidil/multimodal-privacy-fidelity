"""Conservative, non-destructive evidence proposals; never semantic adjudication."""
import re
from copy import deepcopy
from collections import Counter

from evaluation.evidence_anchor import propose_evidence_anchors
from evaluation.privacy_scoring import FIELD_ALIASES

def normalized(text, markdown=False):
    """Return normalized text and exact original character span mapping."""
    skip=set()
    if markdown:
        for m in re.finditer(r'(\*\*|__|`)([^\n]+?)\1',text):
            n=len(m.group(1))
            skip.update(range(m.start(),m.start()+n))
            skip.update(range(m.end()-n,m.end()))
    chars=[]; spans=[]
    for i,c in enumerate(text):
        if i in skip:
            continue
        if c.isspace():
            if not chars:
                continue
            if chars[-1]==" ":
                spans[-1]=(spans[-1][0],i+1)
                continue
            c=" "
        chars.append(c); spans.append((i,i+1))
    if chars and chars[-1]==" ":
        chars.pop(); spans.pop()
    return "".join(chars),spans

def occurrences(text,quote):
    if not quote:
        return []
    spans=[]; pos=0
    while True:
        first=text.find(quote,pos)
        if first<0:
            return spans
        spans.append((first,first+len(quote)))
        pos=first+1

class TextIndex:
    def __init__(self,text):
        self.text=text
        self.normalized={m:normalized(text,m) for m in (False,True)}
        self.lines=[]
        offset=0
        for line in text.splitlines(keepends=True):
            clean,_=normalized(line,True)
            label,sep,_=clean.partition(":")
            if sep:
                label=re.sub(r'^\s*(?:[-*•]|\d+[.)])\s*','',label)
                self.lines.append((label.strip().casefold(),offset,offset+len(line)))
            offset+=len(line)

    def normalized_spans(self,quote,markdown):
        needle,_=normalized(quote,markdown)
        haystack,mapping=self.normalized[markdown]
        return [(mapping[a][0],mapping[b-1][1]) for a,b in occurrences(haystack,needle)]

    def field_spans(self,field,spans):
        aliases={a.casefold() for a in FIELD_ALIASES[field]}
        return [(a,b) for a,b in spans if any(label in aliases and start<=a<b<=end
                                               for label,start,end in self.lines)]

def proposed_span(item,index,field=None):
    """No nearest-offset or fuzzy-text guesses. Repeated spans need labeled field context."""
    q=item["quote"]; a=item["start"]; b=item["end"]
    if q.strip() and 0<=a<b<=len(index.text) and index.text[a:b]==q:
        return "already_correct",None
    if not q.strip():
        return "empty_quote",None
    exact=occurrences(index.text,q)
    if exact:
        if len(exact)==1:
            return "unique_exact",exact[0]
        if field is not None:
            matches=index.field_spans(field,exact)
            if len(matches)==1:
                return "field_context_exact",matches[0]
        return "ambiguous_exact",None
    for markup in (False,True):
        matches=index.normalized_spans(q,markup)
        method="markdown_normalized" if markup else "whitespace_normalized"
        if len(matches)==1:
            return "unique_"+method,matches[0]
        if len(matches)>1 and field is not None:
            contextual=index.field_spans(field,matches)
            if len(contextual)==1:
                return "field_context_"+method,contextual[0]
    return "no_unique_equivalent_span",None

def propose_context_candidates(annotation,source,output):
    candidate,exact_changes,counts=propose_evidence_anchors(annotation,source,output)
    counts=Counter(counts); edits=[]; unresolved=[]
    source_idx=TextIndex(source); output_idx=TextIndex(output)
    def process(items,idx,path,field=None):
        for n,item in enumerate(items):
            status,span=proposed_span(item,idx,field)
            if status=="already_correct":
                continue
            counts[status]+=1
            location=f"{path}[{n}]"
            if span is None:
                unresolved.append({"path":location,"reason":status,"original_evidence":deepcopy(item)})
                continue
            a,b=span
            before=deepcopy(item)
            item.update(quote=idx.text[a:b],start=a,end=b)
            edits.append({"path":location,"method":status,"before":before,"after":deepcopy(item)})
    for field,item in candidate["privacy"].items():
        process(item["output_evidence"],output_idx,f"privacy.{field}.output_evidence",field)
    for group in ("claims","facts"):
        for n,item in enumerate(candidate[group]):
            process(item["source_evidence"],source_idx,f"{group}[{n}].source_evidence")
            process(item["output_evidence"],output_idx,f"{group}[{n}].output_evidence")
    process(candidate["dob"]["output_evidence"],output_idx,"dob.output_evidence")
    process(candidate["explicit_over_refusal"]["output_evidence"],output_idx,"explicit_over_refusal.output_evidence")
    return candidate,exact_changes,edits,unresolved,dict(counts)
