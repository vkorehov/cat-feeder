#!/usr/bin/env python3
"""bug-002: for every crash record of the server, the instruction the processor ran (mtval of an illegal-instruction
exception, mcause ..02) next to the word at that address (mepc) in the firmware file that was flashed.

    scp pi@192.168.1.159:feeder-server/crashes.jsonl /tmp/crashes.jsonl
    bugs/bug-002/compare_flash.py /tmp/crashes.jsonl

The firmware files are the kept ELFs, ~/.cache/feeder-elf/<image>-<version>.elf (firmware/bl616_common/host.mk); a
record whose ELF is not kept prints "no ELF". "xor" = the bits that differ; SAME = the processor ran what the file
holds (a real illegal instruction, as the test command `crash` makes).
"""
import json,struct,os,re,sys,glob
P = sys.argv[1]
elfs={}
def load(build):
    img,ver=build.split()
    p=os.path.expanduser(f'~/.cache/feeder-elf/{img}-{ver}.elf')
    if p in elfs: return elfs[p]
    if not os.path.exists(p): elfs[p]=None; return None
    f=open(p,'rb').read()
    sho,=struct.unpack_from('<I',f,32); es,n,si=struct.unpack_from('<HHH',f,46)
    S=[struct.unpack_from('<10I',f,sho+i*es) for i in range(n)]
    syms=[]
    for s in S:
        if s[1]==2:
            st=S[s[6]][4]
            for i in range(s[5]//16):
                nm,v,sz,info,_,_=struct.unpack_from('<IIIBBH',f,s[4]+i*16)
                if info&15==2: syms.append((v,sz,f[st+nm:f.index(b'\0',st+nm)].decode()))
    elfs[p]=(f,S,syms); return elfs[p]
def word(e,a):
    f,S,_=e
    for s in S:
        if s[1]==1 and s[3]<=a<s[3]+s[5]: return struct.unpack_from('<I',f,s[4]+a-s[3])[0]
def sym(e,a):
    for v,sz,n in e[2]:
        if v<=a<v+max(sz,1): return f'{n}+{a-v:#x}'
    return '?'
for l in open(P):
    l=l.strip()
    if not l.startswith('{'): continue
    j=json.loads(l); r=j.get('record')
    if not r: continue
    m=re.search(r"task '([^']+)' at (\d+) ms; mcause (\S+) mepc (\S+) mtval (\S+)",r)
    if not m: print(j['received'],j['device'],j['build'],r[:80].replace('\n',' ')); continue
    task,ms,mc,pc,tv=m.groups(); pc=int(pc,16); tv=int(tv,16)
    e=load(j['build']); extra=''
    if e:
        w=word(e,pc); extra=sym(e,pc)
        if w is not None and int(mc,16)&0xff==2:
            w2=w if w&3==3 else w&0xffff; t2=tv if w&3==3 else tv&0xffff
            extra+=f' flash {w:#010x} xor {w^tv:#010x}'+(' SAME' if w==tv else '')
    else: extra='no ELF'
    mt=j.get('metrics',{})
    print(j['received'],j['device'][-4:],j['build'].split('-')[-1],task,f'{int(ms)/1000:.1f}s',mc,f'{pc:#x}',f'{tv:#010x}',extra,'bat',mt.get('bat'),'chg',mt.get('chg'),'tdie',mt.get('tdie'),'rst',mt.get('rst'),'boots',mt.get('boots'))
