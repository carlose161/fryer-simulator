"""Tiny ST -> Python translator for the subset of IEC 61131-3 used in plc/st (test helper only).

It is NOT a PLC compiler: it lets the tests run the M172 program in closed loop against the
AHU process model, so a logic change in plc/st/*.st can be checked without the PLC."""
import re, math
TOK = re.compile(r"\s*(16#[0-9A-Fa-f]+|\d+\.\d+|\d+|[A-Za-z_]\w*|:=|<>|>=|<=|[=<>+\-*/(),;.:])")
KW = {"IF","THEN","ELSIF","ELSE","END_IF","AND","OR","NOT","XOR"}

def strip_comments(s): return re.sub(r"\(\*.*?\*\)", " ", s, flags=re.S)

def tokenize(s):
    out=[]; i=0; s=s.rstrip()
    while i < len(s):
        m = TOK.match(s, i)
        if not m:
            if s[i:].strip()=="" : break
            raise SyntaxError("bad char at %r" % s[i:i+30])
        out.append(m.group(1)); i = m.end()
    return out

def parse_vars(text):
    """returns dict name -> (type, init)"""
    vs = {}
    for blk in re.findall(r"VAR(?:_INPUT|_OUTPUT|_GLOBAL)?(?: CONSTANT)?\s(.*?)END_VAR", text, re.S):
        for decl in blk.split(";"):
            decl = decl.strip()
            if not decl: continue
            m = re.match(r"([\w\s,]+):\s*(\w+)\s*(?::=\s*(.+))?$", decl, re.S)
            if not m: raise SyntaxError("decl: "+decl)
            for n in m.group(1).split(","):
                vs[n.strip()] = (m.group(2), m.group(3).strip() if m.group(3) else None)
    return vs

class Tr:
    def __init__(self, toks, local, fbs, glob, progs=()):
        self.t, self.i, self.local, self.fbs, self.glob = toks, 0, local, fbs, glob
        self.progs = set(progs)
        self.lines = []
    def peek(self): return self.t[self.i] if self.i < len(self.t) else None
    def take(self, x=None):
        v = self.t[self.i]
        if x and v.upper()!=x: raise SyntaxError(f"expected {x} got {v} at token {self.i}: {' '.join(self.t[self.i-8:self.i+5])}")
        self.i += 1; return v
    def var(self, n):
        if n in self.local: return f"L[{n!r}]"
        if n in self.glob: return f"G[{n!r}]"
        raise NameError("undeclared "+n)
    def expr(self, stop):
        out=[]; depth=0
        while True:
            v=self.peek()
            if v is None: raise SyntaxError("eof in expr")
            if depth==0 and (v in stop or v.upper() in stop): break
            self.i+=1; u=v.upper()
            if v=="(": depth+=1; out.append("(")
            elif v==")": depth-=1; out.append(")")
            elif u=="AND": out.append(" and ")
            elif u=="OR":
                out.append(" | " if self.peek().startswith("16#") else " or ")
            elif u=="NOT": out.append(" not ")
            elif v=="=": out.append("==")
            elif v=="<>": out.append("!=")
            elif v.startswith("16#"): out.append(str(int(v[3:],16)))
            elif re.match(r"\d", v): out.append(v)
            elif u in ("TRUE","FALSE"): out.append(u.title())
            elif re.match(r"[A-Za-z_]", v):
                if self.peek()=="(": out.append("F_"+u)
                elif self.peek()==".":
                    self.i+=1; fld=self.take(); out.append(f"L[{v!r}].{fld}")
                else: out.append(self.var(v))
            else: out.append(v)
        return "".join(out)
    def stmts(self, ind, ends):
        while True:
            v=self.peek()
            if v is None or v.upper() in ends: return
            u=v.upper()
            if u=="IF":
                self.take("IF"); c=self.expr({"THEN"}); self.take("THEN")
                self.lines.append(" "*ind+f"if {c}:"); n=len(self.lines)
                self.stmts(ind+4, {"ELSIF","ELSE","END_IF"}); 
                if len(self.lines)==n: self.lines.append(" "*(ind+4)+"pass")
                while self.peek().upper()=="ELSIF":
                    self.take(); c=self.expr({"THEN"}); self.take("THEN")
                    self.lines.append(" "*ind+f"elif {c}:"); n=len(self.lines)
                    self.stmts(ind+4, {"ELSIF","ELSE","END_IF"})
                    if len(self.lines)==n: raise SyntaxError("empty ELSIF")
                if self.peek().upper()=="ELSE":
                    self.take(); self.lines.append(" "*ind+"else:"); n=len(self.lines)
                    self.stmts(ind+4, {"END_IF"})
                    if len(self.lines)==n: raise SyntaxError("empty ELSE")
                self.take("END_IF"); self.take(";")
            elif v==";": raise SyntaxError("empty statement")
            else:
                name=self.take()
                if self.peek()==":=":
                    self.take(); e=self.expr({";"}); self.take(";")
                    self.lines.append(" "*ind+f"{self.var(name)} = coerce({name!r}, {e})")
                elif self.peek()=="(" and name in self.progs:
                    self.take("("); self.take(")"); self.take(";")
                    self.lines.append(" "*ind+f"PROGS[{name!r}]()")
                elif self.peek()=="(":
                    if name not in self.fbs: raise NameError("unknown FB instance "+name)
                    self.take("("); args=[]
                    while self.peek()!=")":
                        a=self.take(); self.take(":="); e=self.expr({",",")"}); args.append(f"{a}={e}")
                        if self.peek()==",": self.take()
                    self.take(")"); self.take(";")
                    self.lines.append(" "*ind+f"L[{name!r}].call({', '.join(args)})")
                else: raise SyntaxError("bad stmt at "+name+" "+str(self.peek()))

def clamp(lo,x,hi): return max(lo,min(hi,x))
def rnd(x): return int(math.floor(x+0.5)) if x>=0 else -int(math.floor(-x+0.5))
FUNCS = dict(F_LIMIT=clamp, F_MAX=max, F_MIN=min, F_EXP=math.exp,
    F_INT_TO_REAL=float, F_UINT_TO_REAL=float, F_UINT_TO_INT=int, F_INT_TO_UINT=lambda x: int(x) & 0xFFFF,
    F_REAL_TO_INT=lambda x: max(-32768,min(32767,rnd(x))), F_REAL_TO_UINT=lambda x: rnd(x) & 0xFFFF)
DEF = {"REAL":0.0,"INT":0,"UINT":0,"WORD":0,"BOOL":False}

def compile_pou(path, glob_types):
    raw=open(path,encoding="utf-8").read(); src=strip_comments(raw)
    m=re.search(r"(PROGRAM|FUNCTION_BLOCK)\s+(\w+)(.*?)END_\1", src, re.S)
    kind,name,inner=m.groups()
    vs=parse_vars(inner)
    body=re.sub(r"VAR(?:_INPUT|_OUTPUT)?(?: CONSTANT)?\s.*?END_VAR","",inner,flags=re.S)
    return kind,name,vs,tokenize(body)

class POU:
    def __init__(self, name, vs, toks, glob, glob_types, fbtypes, progs=None, consts=()):
        self.types={k:t for k,(t,_) in vs.items()}; self.types.update(glob_types)
        self.consts=set(consts)
        fbs={k for k,(t,_) in vs.items() if t in fbtypes}
        tr=Tr(toks, set(vs), fbs, set(glob_types), (progs or {}).keys()); tr.stmts(4, set())
        if tr.i!=len(toks): raise SyntaxError("trailing tokens")
        code="def run(L,G):\n"+"\n".join(tr.lines)+"\n"
        ns=dict(FUNCS); ns["coerce"]=self.coerce; ns["PROGS"]=progs if progs is not None else {}; exec(code, ns); self.run=ns["run"]; self.code=code
        self.L={}
        for k,(t,init) in vs.items():
            if t in fbtypes: self.L[k]=fbtypes[t]()
            elif init is None: self.L[k]=DEF[t]
            else:
                e=init.replace("TRUE","True").replace("FALSE","False"); self.L[k]=eval(e, dict(FUNCS))
                if t=="REAL": self.L[k]=float(self.L[k])
        self.G=glob
    def coerce(self, name, v):
        if name in self.consts: raise AssertionError("write to constant "+name)
        t=self.types[name]
        if t=="BOOL": return bool(v)
        if t=="REAL": return float(v)
        if t=="INT":
            assert isinstance(v,int) or float(v).is_integer(), (name,v); v=int(v); assert -32768<=v<=32767,(name,v); return v
        if t in("UINT","WORD"):
            assert isinstance(v,int) or float(v).is_integer(), (name,v); v=int(v); assert 0<=v<=65535,(name,v); return v
        return v
