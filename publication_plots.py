# SPDX-License-Identifier: GPL-3.0-only
"""Draw the JAMIA multipanel figures from anonymous, panel-specific counts."""
from pathlib import Path
from collections import Counter, defaultdict
from statistics import mean,median
import argparse
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
from matplotlib.transforms import ScaledTranslation
import numpy as np
from panel_counts import read,PROFESSIONS as G,DOMAINS as D,YEARS

W=7.14
INK='#202020'
P=['#4878D0','#EE854A','#6ACC64']
NAMES=['Medicine','Dentistry','Korean medicine']
PROF=dict(zip(G,P))
# Quantitative foundations combines mathematics and programming in this edition.
COL=['#956CB4','#DC7EC0','#878787','#926843','#D65F5F']
LAB=['Quantitative\nfoundations','AI and machine\nlearning','Data science','Health\ninformatics','Clinical\napplications']
ONE=['Quantitative foundations','AI and machine learning','Data science','Health informatics','Clinical applications']
font='Arial' if any(x.name=='Arial' for x in fm.fontManager.ttflist) else 'DejaVu Sans'
mpl.rcParams.update({'font.family':font,'font.size':8.4,'axes.labelsize':8.6,
    'text.color':INK,'axes.edgecolor':INK,'axes.labelcolor':INK,'axes.linewidth':.68,
    'xtick.labelsize':7.8,'ytick.labelsize':7.8,'xtick.major.size':3.3,'ytick.major.size':3.3,
    'xtick.major.width':.63,'ytick.major.width':.63,'xtick.color':INK,'ytick.color':INK,
    'xtick.major.pad':2.6,'ytick.major.pad':2.6,'axes.spines.top':False,'axes.spines.right':False,
    'figure.facecolor':'white','legend.frameon':False,'legend.fontsize':7.7,
    'pdf.fonttype':42,'ps.fonttype':42,'hatch.linewidth':.46,'axes.labelpad':4.2})

def fig(h):
    return plt.figure(figsize=(W,h),dpi=150)
def axes(f,x,y,w,h):
    # Dimensions in inches from the upper left.
    H=f.get_figheight()
    return f.add_axes([x/W,1-(y+h)/H,w/W,h/H])
def label(f,k,x,y,s=''):
    f.text(x/W,1-y/f.get_figheight(),k,va='top',ha='left',weight='bold',fontsize=12.5,color='black')
    if s:f.text((x+.235)/W,1-(y+.021)/f.get_figheight(),s,va='top',ha='left',fontsize=9.1)
def legend(f,items,x,y,cols=None,size=7.8,spacing=1.3):
    return f.legend(handles=items,ncol=cols or len(items),loc='upper center',
                    bbox_to_anchor=(x/W,1-y/f.get_figheight()),fontsize=size,
                    handlelength=1.25,columnspacing=spacing,handletextpad=.42,borderaxespad=0.,borderpad=.05)
def protags(patch=False):
    return [Patch(fc=c,ec=INK,lw=.55,label=n) if patch else
            Line2D([],[],ls='',marker='o',ms=5.1,mfc=c,mec=INK,mew=.5,label=n)
            for c,n in zip(P,NAMES)]
def save(f,out,num):
    out.mkdir(exist_ok=True,parents=True)
    f.savefig(out/f'Figure_{num}.pdf',metadata={'CreationDate':None,'ModDate':None,
             'Title':f'Figure {num}','Creator':'Matplotlib'})
    plt.close(f)
def rows(path,key):
    return read(path/(key+'.csv'))
def expand(path,key):
    return [r for r in rows(path,key) for _ in range(int(r['frequency']))]
def dot(ax,x,y,dx,fc,edge,ms,lw=.43,dy=0):
    # Ties are displaced in screen points, preserving exact coordinates in data.
    trans=ax.transData+ScaledTranslation(dx/72,dy/72,ax.figure.dpi_scale_trans)
    ax.plot([x],[y],marker='o',ms=ms,mec=edge,mfc=fc,mew=lw,ls='',
            clip_on=False,transform=trans,zorder=5)
def points(ax,records,xkey,ykey,flag=None,step=6.3,ms=5.2):
    by=defaultdict(list)
    for r in records:by[float(r[xkey]),float(r[ykey])].append(r)
    for (x,y),rr in by.items():
        rr=sorted(rr,key=lambda r:(G.index(r['profession']),r.get(flag,'0')))
        for j,r in enumerate(rr):
            color=PROF[r['profession']]
            op=flag and r[flag]=='1'
            dx=(j-(len(rr)-1)/2)*step
            dy=0
            if xkey=='known' and x==y:
                # Move tied points along the identity line rather than across it.
                slope=ax.transData.get_matrix()[1,1]/ax.transData.get_matrix()[0,0]
                dx/=np.hypot(1,slope)
                dy=dx*slope
            dot(ax,x,y,dx,'white' if op else color,
                color if op else INK,ms,.91 if op else .42,dy=dy)
    assert sum(map(len,by.values()))==len(records)

def domain_bars(ax,vals,unit,ticks,xmax,denom=None):
    yy=list(range(4,-1,-1))
    ax.barh(yy,vals,color=COL,edgecolor=INK,linewidth=.54,height=.61)
    ax.set_xlim(0,xmax);ax.set_xticks(ticks);ax.spines['bottom'].set_bounds(0,ticks[-1])
    ax.set_yticks(yy,LAB,fontsize=7.65);ax.set_ylim(-.55,4.55)
    for y,v in zip(yy,vals):
        a=f'{v:g}' if not denom else f'{100*v/denom:.1f}% ({v:g})'
        ax.text(v+xmax*.021,y,a,va='center',fontsize=7.35)
    ax.set_xlabel(unit)
def means(ax,rr,key,ylim,yticks,title,flag=None):
    for i,g in enumerate(G):
        ar=[r for r in rr if r['profession']==g]
        ax.bar(i,mean([float(r[key]) for r in ar]),width=.69,color=P[i],edgecolor=INK,lw=.6,alpha=.91)
        ylevels=defaultdict(list)
        for r in ar:ylevels[float(r[key])].append(r)
        for y,points_at_y in ylevels.items():
            n=len(points_at_y)
            # One mark per program, including baseline observations.
            step=min(3.9,(30.0 if ylim<12 and key!='known' else 28.5)/max(n-1,1))
            size=min(2.85,step*.88)
            for j,r in enumerate(sorted(points_at_y,key=lambda k:k.get(flag,'0'))):
                empty=flag and r[flag]=='1'
                dot(ax,i,y,(j-(n-1)/2)*step,'white' if empty else '#252525',
                    '#141414' if empty else 'none',size,.58 if empty else 0)
    ax.set_xlim(-.55,2.55);ax.set_ylim(-ylim*.05,ylim);ax.set_yticks(yticks)
    ax.set_ylabel(title);ax.set_xticks(range(3),NAMES,rotation=30,ha='right',rotation_mode='anchor',fontsize=7.4)
    ax.tick_params(axis='x',pad=3.5)
    ax.spines['left'].set_bounds(-ylim*.05,ylim)
def figure1(source,out):
    data=expand(source,'course_counts')
    x={r['domain']:int(r['courses']) for r in rows(source,'placement') if r['scope']=='any'}
    f=fig(5.73)
    for k,x0 in zip('abc',[.043,2.85,5.025]):label(f,k,x0,.042)
    domain_bars(axes(f,1.12,.265,1.58,1.84),[x[d] for d in D],'Courses',[0,30,60,90,120],130)
    means(axes(f,3.35,.265,1.53,1.84),data,'listed',11.8,[0,2,4,6,8,10],'Courses listed per program')
    means(axes(f,5.49,.265,1.53,1.84),data,'required',5.45,range(6),'Required courses per program','unclear')
    label(f,'d',.043,2.86)
    ax=axes(f,.67,3.09,6.30,2.13)
    ax.set(xlim=(.5,4.5),ylim=(0,11.95),xticks=[1,2,3,4],yticks=[0,2,4,6,8,10],
           xlabel='Number of domains represented',ylabel='Courses listed per program')
    points(ax,data,'domains','listed',step=7.3,ms=6)
    ax.legend(handles=protags(),loc='upper left',borderpad=.36,frameon=True,
              framealpha=1,edgecolor='#bbbbbb',handletextpad=.32,handlelength=1.3)
    save(f,out,1)

def figure2(source,out):
    f=fig(5.13)
    routes={(r['group'],r['domain']):r for r in rows(source,'routes')}
    y=list(range(4,-1,-1))
    legend(f,[Line2D([],[],ls='',marker='o',ms=5.3,mec=INK,mfc=fill,mew=.8,label=t)
              for fill,t in [('white','Listed'),(INK,'Required')]],4.1,.035)
    label(f,'a',.04,.035)
    for i,g in enumerate(G):
        ax=axes(f,1.40+1.92*i,.555,1.70,1.49)
        pop=int(routes[g,'D1']['frame'])
        ax.set_title(f'{NAMES[i]} (n = {pop})',fontsize=8.35,pad=6)
        ax.set_yticks(y,LAB if not i else ['']*5,fontsize=7.6)
        ax.set_ylim(-.54,4.54);ax.set_xlim(0,100);ax.set_xticks([0,25,50,75,100])
        ax.tick_params(axis='y',length=0,pad=5);ax.spines['left'].set_visible(False)
        for yy,d in zip(y,D):
            a=routes[g,d]
            req,lst=[int(a[k])*100/pop for k in ['required','listed']]
            ax.hlines(yy,0,100,color='#dddddd',lw=.5)
            ax.hlines(yy,req,lst,color=P[i],lw=1.3)
            dot(ax,lst,yy,0,'white',INK,5.2,.76)
            dot(ax,req,yy,0,P[i],INK,5.35,.6)
    f.text(4.15/W,1-2.30/5.13,'Programs (%)',ha='center',va='top',fontsize=8.6)
    label(f,'b',.04,2.62)
    ax=axes(f,1.23,3.035,2.28,1.56)
    kinds=['required','other_only','unresolved_without_required']
    fills=['#536D8B','#c4cfdb','white']
    legend(f,[Patch(facecolor=t,edgecolor=INK,lw=.5,label=l) for t,l in zip(fills,['Required','Other options','Unclear'])],
             1.94,2.67,size=7.35,spacing=1.05)
    for d,yy in zip(D,y):
        r=routes['Overall',d];v=0
        for j,k in enumerate(kinds):
            n=int(r[k]);length=n*100/int(r['listed'])
            ax.barh(yy,length,left=v,height=.61,color=fills[j],edgecolor=INK,lw=.48)
            ax.text(v+length/2,yy,str(n),va='center',ha='center',fontsize=7.05,color='white' if j==0 else 'black')
            v+=length
        assert abs(v-100)<.0001
    ax.set_yticks(y,LAB,fontsize=7.55);ax.set(ylim=(-.55,4.55),xlim=(0,100),xticks=[0,25,50,75,100])
    ax.set_xlabel('Programs listing a course (%)',fontsize=8.05)
    ax.tick_params(axis='y',length=0,pad=5)
    label(f,'c',3.75,2.62)
    legend(f,protags(),5.55,2.66,size=7.1,spacing=.74)
    dd=expand(source,'subject_credits')
    for i,(d,title) in enumerate(zip(['D2','D3'],['AI and machine learning','Data science'])):
        ax=axes(f,4.27+i*1.48,3.165,1.24,1.43)
        ax.set_title(title,fontsize=7.6,pad=4.5)
        ax.set(ylim=(0,9.8),xlim=(-.53,1.53),yticks=range(0,10,2))
        ax.set_xticks([0,1],['Required','Other\noptions'],fontsize=7.15)
        if i==0:ax.set_ylabel('Credits per program',fontsize=8.05)
        else:ax.tick_params(axis='y',labelleft=False)
        for j,status in enumerate(['required','other']):
            gg=[r for r in dd if r['domain']==d and r['status']==status]
            assert len(gg)==int(routes['Overall',d]['required' if j==0 else 'other_only'])
            values=[float(r['credits']) for r in gg]
            group=defaultdict(list)
            for r in gg:group[float(r['credits'])].append(r)
            for v,rr in group.items():
                for h,r in enumerate(sorted(rr,key=lambda r:G.index(r['profession']))):
                    dot(ax,j,v,(h-(len(rr)-1)/2)*5.22,PROF[r['profession']],INK,4.5)
            ax.hlines(median(values),j-.438,j+.438,color=INK,lw=1.1,zorder=3)
    save(f,out,2)

def figure3(source,out):
    f=fig(6.53)
    data=expand(source,'combinations')
    legend(f,protags(True),5.11,.095,size=7.65,spacing=1.2)
    for i,(key,name) in enumerate([('listed','Listed courses'),('required','Required courses')]):
        dd=[r for r in data if r['scope']==key and r['combination']!='none']
        n=len(dd)
        freq=Counter(r['combination'] for r in dd)
        cols=sorted(freq,key=lambda a:(-freq[a],a))
        by=Counter((r['profession'],r['combination']) for r in dd)
        top=.07+3.24*i
        label(f,'ab'[i],.035,top,f'{name} ({n} programs)')
        ax=axes(f,1.575,top+.292,5.46,1.46)
        y=axes(f,1.575,top+1.83,5.46,1.162)
        idx=np.arange(len(cols))
        base=np.zeros(len(cols))
        for g,color in zip(G,P):
            counts=np.array([by[g,k] for k in cols])
            ax.bar(idx,counts,width=.68,bottom=base,facecolor=color,edgecolor=INK,lw=.5)
            base+=counts
        ax.set(xlim=(-.56,len(cols)-.44),ylim=(0,22.8),xticks=[],yticks=[0,5,10,15,20],ylabel='Programs')
        ax.spines['left'].set_bounds(0,20)
        for j,v in enumerate(base):
            ax.text(j,v+.45,f'{v:g}',ha='center',va='bottom',fontsize=7.85)
        y.set_xlim(ax.get_xlim());y.set_ylim(-.5,4.5);y.set_yticks(range(5),ONE[::-1],fontsize=7.55)
        y.set_xticks([]);y.tick_params(axis='y',length=0,pad=5)
        for sp in y.spines.values():sp.set_visible(False)
        for k in range(5):
            y.hlines(k,-.48,len(cols)-.52,color='#ededed',lw=.47,zorder=0)
        for j,namecol in enumerate(cols):
            on=[4-D.index(x) for x in namecol.split('+')]
            off=[n for n in range(5) if n not in on]
            y.scatter([j]*len(off),off,facecolor='#e0e0e0',edgecolor='#c9c9c9',lw=.48,s=22,zorder=2)
            y.vlines(j,min(on),max(on),color='#292929',lw=1.6,zorder=1)
            y.scatter([j]*len(on),on,s=35,edgecolor='none',color='#2e2e2e',zorder=4)
    save(f,out,3)

def figure4(source,out):
    f=fig(5.68)
    rr=expand(source,'credit_counts')
    volume=sum(float(r['known']) for r in rr)
    data=[r for r in rr if r['missing']=='0']
    xx={r['domain']:float(r['full']) for r in rows(source,'credits') if r['group']=='Overall'}
    for k,x0 in zip('abc',[.04,3.135,5.12]):label(f,k,x0,.045)
    domain_bars(axes(f,1.10,.285,1.93,1.86),[xx[d] for d in D],'Credits',[0,50,100,150,200,250],386,volume)
    means(axes(f,3.60,.285,1.4,1.86),data,'known',22.5,range(0,21,5),'Total credits per program')
    means(axes(f,5.61,.285,1.4,1.86),data,'required',9.75,range(0,10,2),'Required credits per program','unclear')
    label(f,'d',.04,2.875)
    ax=axes(f,.66,3.135,6.29,2.03)
    ax.set(xlim=(0,22),ylim=(-.52,10.22),yticks=range(0,11,2),xticks=range(0,23,2),
           ylabel='Required credits',xlabel='Total credits per program')
    ax.spines['left'].set_bounds(-.52,10)
    ax.plot([0,10],[0,10],dashes=(3,2),color='#828282',lw=.8)
    points(ax,data,'known','required','unclear',step=4.48,ms=3.86)
    items=protags()+[Line2D([],[],ls='',marker='o',ms=4.9,mec=INK,mfc='white',mew=.85,label='Unclear requirement for ≥1 course')]
    ax.legend(handles=items,loc='upper right',frameon=True,edgecolor='#bbbbbb',fontsize=7.5,
              borderpad=.45,handlelength=1.25,handletextpad=.42,framealpha=1.)
    save(f,out,4)
def figure5(source,out):
    f=fig(5.54)
    place={(r['domain'],r['scope']):r for r in rows(source,'placement')}
    label(f,'a',.04,.055)
    ax=axes(f,1.11,.483,2.05,1.856)
    for i,(key,col,txt) in enumerate([('pre','#536D8B','Preprofessional'),('professional','#c4cfdb','Professional')]):
        values=[int(place[d,'any'][key]) for d in D]
        yy=np.arange(4,-1,-1)+(.164 if i==0 else -.164)
        ax.barh(yy,values,height=.29,color=col,edgecolor=INK,lw=.44,label=txt)
        for y,v in zip(yy,values):ax.text(v+1.55,y,str(v),fontsize=7.1,va='center')
    ax.set_yticks(np.arange(4,-1,-1),LAB,fontsize=7.3)
    ax.set(xlim=(0,92),xticks=[0,20,40,60,80],ylim=(-.52,4.52),xlabel='Courses')
    ax.spines['bottom'].set_bounds(0,80)
    legend(f,ax.get_legend_handles_labels()[0],1.79,.135,size=7.5)
    label(f,'b',3.4,.055)
    ax=axes(f,3.975,.483,3.02,1.856)
    points_data=expand(source,'phase_counts')
    ax.set(xlim=(-.49,5.49),ylim=(-.28,3.41),xticks=range(6),yticks=range(4),
           xlabel='Preprofessional courses',ylabel='Professional courses')
    ax.spines['left'].set_bounds(-.28,3.41)
    for v in range(4):ax.axhline(v,color='#E2E2E2',lw=.5,zorder=0)
    for i in range(6):
        for j in range(4):
            rr=sorted([r for r in points_data if int(r['pre'])==i and int(r['professional'])==j],key=lambda r:(G.index(r['profession']),r['incomplete']))
            for k,r in enumerate(rr):
                h=k//6 if len(rr)>6 else 0
                count=min(6,len(rr)-h*6)
                x=(k%6-(count-1)/2)*5.3
                y=h*5.58 if len(rr)>6 else 0
                color=PROF[r['profession']]
                op=r['incomplete']=='1'
                dot(ax,i,j,x,'white' if op else color,color if op else INK,4.42,.98 if op else .45,dy=y)
    legend(f,protags(),5.39,.135,size=7.4,spacing=.72)
    import json
    sizes=json.loads((source/'year_denominators.json').read_text(encoding='utf-8'))
    count=Counter()
    for r in rows(source,'year_counts'):
        count[r['domain'],r['year'],r['required']]+=int(r['frequency'])
    for a,(titles,flags) in enumerate([('All courses',('0','1')),('Required courses',('1',))]):
        label(f,'cd'[a],.04+3.29*a,2.985,titles+f" (n = {sizes[('all','required')[a]]})")
        ax=axes(f,.75+3.29*a,3.345,2.42,1.656)
        m=np.array([[sum(count[d,yr,b] for b in flags) for d in D] for yr in YEARS])
        im=mpl.cm.ScalarMappable(norm=mpl.colors.Normalize(vmin=0,vmax=34),cmap='YlOrRd')
        ax.set(xlim=(-.5,4.5),ylim=(5.5,-.5))
        ax.set_aspect('auto')
        for i in range(len(YEARS)):
            for j in range(len(D)):
                v=m[i,j]
                if v:ax.add_patch(plt.Rectangle((j-.5,i-.5),1,1,facecolor=im.to_rgba(v),lw=0))
                if v:ax.text(j,i,str(v),ha='center',va='center',fontsize=8,color='white' if v>=20 else INK)
                else:ax.add_patch(plt.Rectangle((j-.5,i-.5),1,1,fc='white',ec='none'))
        ax.axhline(1.5,color='#888888',linewidth=.67)
        ax.set_yticks(range(6),['Pre-1','Pre-2+','Med-1','Med-2','Med-3','Med-4'])
        ax.set_xticks(range(5),['Quant.','AI/ML','Data\nscience','Health\ninform.','Clinical\nappl.'],fontsize=7.2)
        ax.tick_params(length=0,pad=4)
        for sp in ax.spines.values():sp.set_visible(False)
    cb=f.colorbar(im,cax=axes(f,6.655,3.345,.102,1.656),ticks=[0,10,20,30])
    cb.solids.set_rasterized(False)
    cb.ax.tick_params(labelsize=7.15,width=.4,length=2,pad=3)
    cb.outline.set_linewidth(.36)
    save(f,out,5)
def main(source,output):
    for draw in (figure1,figure2,figure3,figure4,figure5):draw(source,output)
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--source',type=Path,required=True)
    a.add_argument('--output',type=Path,required=True)
    opt=a.parse_args()
    main(opt.source,opt.output)
