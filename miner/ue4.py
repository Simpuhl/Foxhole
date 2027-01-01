"""Minimal reader for Foxhole's cooked UE4 packages (tagged properties): packages, skeletal meshes, static meshes."""
import struct
import numpy as np
class R:
    def __init__(s,b,p=0): s.b=b;s.p=p
    def u(s,f):
        v=struct.unpack_from('<'+f,s.b,s.p);s.p+=struct.calcsize('<'+f);return v[0] if len(v)==1 else v
    def i(s): return s.u('i')
    def fs(s):
        l=s.i()
        if l<0: r=s.b[s.p:s.p-2*l-2].decode('utf-16le');s.p-=2*l
        else: r=s.b[s.p:s.p+max(l-1,0)].decode('latin1');s.p+=l
        return r
    def bulk(s):
        e,n=s.u('ii');d=s.b[s.p:s.p+e*n];s.p+=e*n;return e,n,d
INTS={'Int8Property':'b','Int16Property':'h','UInt16Property':'H','UInt32Property':'I','Int64Property':'q','UInt64Property':'Q','DoubleProperty':'d'}
class Pkg:
    def __init__(s,b,ref=''):
        s.ref_name=ref;s.b=b;r=R(b)
        assert r.u('I')==0x9E2A83C1; assert r.i()==-7; r.u('iii'); assert r.i()==0
        s.hdr=r.i();r.fs();r.u('I');nc,no,_,_,ec,eo,ic,io=r.u('8i')
        r.p=no;s.names=[]
        for _ in range(nc): s.names.append(r.fs());r.u('HH')
        r.p=io;s.imports=[]
        for _ in range(ic):
            cp=s.nm(r);cn=s.nm(r);o=r.i();s.imports.append((cn,o,s.nm(r)))
        r.p=eo;s.exports=[]
        for _ in range(ec):
            c,sup,t,o=r.u('4i');n=s.nm(r);r.u('I');sz,off=r.u('qq');r.p+=12+16+12+20
            s.exports.append(dict(cls=c,sup=sup,template=t,outer=o,name=n,size=sz,off=off))
    def nm(s,r):
        i,n=r.u('ii');return s.names[i]+(f'_{n-1}' if n else '')
    def ref(s,i):
        if i==0:return None
        if i>0:return s.exports[i-1]['name']
        c,o,n=s.imports[-i-1];return (s.ref(o)+'.' if o else '')+n
    def cls(s,e): return (s.ref(e['cls']) or '').split('.')[-1]
    def props(s,r):
        out={}
        while True:
            n=s.nm(r)
            if n=='None':return out
            t=s.nm(r);sz,ix=r.u('ii');extra=None
            if t=='StructProperty': extra=s.nm(r);r.p+=16
            elif t=='BoolProperty': extra=r.u('B')
            elif t in('ByteProperty','EnumProperty','ArrayProperty','SetProperty'): extra=s.nm(r)
            elif t=='MapProperty': extra=(s.nm(r),s.nm(r))
            if r.u('B'): r.p+=16
            st=r.p
            try:v=s.val(r,t,extra,sz)
            except Exception as ex: v=f'<{t} {ex}>'
            r.p=st+sz;out[n if not ix else f'{n}[{ix}]']=v
    def val(s,r,t,x,sz):
        if t=='BoolProperty':return bool(x)
        if t=='IntProperty':return r.i()
        if t in INTS:return r.u(INTS[t])
        if t=='FloatProperty':return r.u('f')
        if t in('ObjectProperty','ClassProperty'):return s.ref(r.i())
        if t=='NameProperty':return s.nm(r)
        if t=='StrProperty':return r.fs()
        if t=='ByteProperty':return s.nm(r) if x!='None' else r.u('B')
        if t=='EnumProperty':return s.nm(r)
        if t=='SoftObjectProperty':return s.nm(r)
        if t=='StructProperty':return s.st(r,x,sz)
        if t=='ArrayProperty':
            n=r.i()
            if x=='StructProperty':
                s.nm(r);s.nm(r);sz2,_=r.u('ii');sn=s.nm(r);r.p+=17
                return [s.st(r,sn,sz2//max(n,1)) for _ in range(n)]
            return [s.val(r,x,None if x!='ByteProperty' else 'None',0) for _ in range(n)]
        if t=='MapProperty':                                # a list of (key, value); structs inside are tagged properties
            kt,vt=x
            one=lambda q:s.props(r) if q=='StructProperty' else s.val(r,q,'None',0)
            for _ in range(r.i()):one(kt)                   # keys to remove from the parent's map
            return [(one(kt),one(vt)) for _ in range(r.i())]
        if t=='TextProperty':
            r.u('I');h=r.u('b')
            return (r.fs(),r.fs(),r.fs())[2] if h==0 else ''
        return f'<{t}>'
    def st(s,r,n,sz):
        if n in('Vector','Rotator'):return r.u('3f')
        if n in('Quat','LinearColor','Vector4'):return r.u('4f')
        if n=='Vector2D':return r.u('2f')
        if n=='Color':return r.u('4B')
        if n=='Guid':r.p+=16;return 'guid'
        if n=='Box':r.p+=25;return 'box'
        if n in('SoftObjectPath','SoftClassPath'): a=s.nm(r);r.fs();return a
        if n=='IntPoint':return r.u('ii')
        if n in('GameplayTagContainer',): return [s.nm(r) for _ in range(r.i())]
        if n=='PerPlatformFloat': return r.u('if')[1]
        if n=='PerPlatformInt': return r.u('ii')[1]
        return s.props(r)
    def export(s,e):
        r=R(s.b,e['off']);return s.props(r),r

def skelmesh(k,verbose=False):
    e=next(x for x in k.exports if k.cls(x)=='SkeletalMesh');pr,r=k.export(e);end=e['off']+e['size']
    if r.i(): r.p+=16
    r.u('BB');bounds=r.u('7f');mats=[]
    for _ in range(r.i()):
        m=k.ref(r.i());slot=k.nm(r)
        if r.i(): k.nm(r)
        r.u('ii4f');mats.append((slot,m))
    bones=[]
    for _ in range(r.i()): n=k.nm(r);bones.append((n,r.i()))
    pose=[r.u('10f') for _ in range(r.i())]
    for _ in range(r.i()): k.nm(r);r.i()
    if verbose:print(k.ref_name,bounds,mats,len(bones),hex(r.p))
    cooked=r.i();nl=r.i()
    if verbose:print('cooked',cooked,'lods',nl)
    # LOD0
    r.u('BB');out_,inl=r.u('ii');req=r.i();r.p+=2*req;secs=[]
    for _ in range(r.i()):
        sf=r.u('BB');mi,bi,nt,rt,cs,bv=r.u('HIIiiI');n=r.i();r.p+=64*n;bm=[r.u('H') for _ in range(r.i())]
        nv,mx,cl=r.u('iih');r.p+=20
        secs.append(dict(mat=mi,base=bi,tris=nt,bv=bv,nv=nv,bm=bm,mx=mx,at=r.p));
        s_dup(r,sf);dis=r.i();secs[-1]['dis']=dis
    n=r.i();r.p+=2*n;bs=r.u('I')
    if verbose:print('inl',inl,'secs',[(s['mat'],s['tris'],s['nv'],s['mx'],s['dis']) for s in secs],'buf',bs,hex(r.p))
    if not inl: raise ValueError('not inline')
    r.u('BB');dt=r.u('B');es,c,d=r.bulk();idx=np.frombuffer(d,{2:'<u2',4:'<u4'}[es]).astype(np.int64)
    st,nv=r.u('II');es,c,d=r.bulk();pos=np.frombuffer(d,'<f4').reshape(-1,3).copy()
    r.u('BB');ntc,nv2,full,hi=r.u('IIii');es,c,d=r.bulk()
    if hi: tan=np.frombuffer(d,'<i2').reshape(-1,2,4)/32767.
    else: tan=np.frombuffer(d,'i1').reshape(-1,2,4)/127.
    es,c,d=r.bulk();uv=np.frombuffer(d,'<f4' if full else '<f2').reshape(-1,ntc,2).astype('f4')
    # skin weights
    sw=None;p0=r.p
    try:
        r.u('BB');extra,st_,nw=r.u('iII');es,c,d=r.bulk();k_=8 if extra else 4
        a=np.frombuffer(d,'u1').reshape(nw,-1);bi=a[:,:k_].astype(int);wt=a[:,k_:2*k_]/255.
        sw=(bi,wt)
    except Exception as ex:
        if verbose:print('weights',ex,k.b[p0:p0+24].hex())
    if verbose:print('verts',nv,'tris',len(idx)//3,'uvs',ntc,'left',end-r.p)
    return dict(pos=pos,idx=idx,nrm=tan[:,1,:3],tan=tan[:,0,:3],bin=tan[:,1,3],uv=uv[:,0],secs=secs,mats=mats,bones=bones,pose=pose,sw=sw,props=pr,pkg=k)
def s_dup(r,sf):
    if not sf[1]&1:
        n=r.i();r.p+=4*n;n=r.i();r.p+=8*n
def statmesh(k):
    e=next(x for x in k.exports if k.cls(x)=='StaticMesh');pr,r=k.export(e)
    if r.i(): r.p+=16
    r.u('BB');r.i();r.i();r.i();r.p+=16;ns=r.i();r.p+=4*ns
    assert r.i()>=1
    r.u('BB');secs=[]
    for _ in range(r.i()):
        a=r.u('7i');secs.append(dict(mat=a[0],base=a[1],tris=a[2]))
    r.u('f');assert r.i()==0;assert r.i()==1
    r.u('BB');st,nv=r.u('II');es,c,d=r.bulk();pos=np.frombuffer(d,'<f4').reshape(-1,3).copy()
    r.u('BB');ntc,n2,full,hi=r.u('IIii');es,c,d=r.bulk()
    tan=np.frombuffer(d,'<i2').reshape(-1,2,4)/32767. if hi else np.frombuffer(d,'i1').reshape(-1,2,4)/127.
    es,c,d=r.bulk();uv=np.frombuffer(d,'<f4' if full else '<f2').reshape(-1,ntc,2).astype('f4')
    r.u('BB');cs,cn=r.u('II')
    if cn: r.bulk()
    b32=r.i();es,c,d=r.bulk();idx=np.frombuffer(d,'<u4' if b32 else '<u2').astype(np.int64)
    mats=[(str(m.get('MaterialSlotName')),m.get('MaterialInterface')) for m in pr.get('StaticMaterials',[])]
    return dict(pos=pos,idx=idx,nrm=tan[:,1,:3],tan=tan[:,0,:3],bin=tan[:,1,3],uv=uv[:,0],secs=secs,mats=mats)
