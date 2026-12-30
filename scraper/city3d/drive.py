# process every raster that has arrived and isn't done; SHARD of 2
import os,glob,sys,time,pickle,proc
k=int(sys.argv[1]);end=time.time()+float(sys.argv[2]);os.makedirs('out',exist_ok=True)
while time.time()<end:
    todo=[f[4:-4] for f in glob.glob('ras/*.npz') if time.time()-os.path.getmtime(f)>5 and not os.path.exists(f'out/{f[4:-4]}.pkl')]
    todo=[a for a in todo if (int(a.split('_')[0])*7+int(a.split('_')[1]))%2==k]
    if not todo:break
    todo.sort(key=lambda a:(int(a[:4])-4270)**2+(int(a[5:])-6216)**2);a=todo[0]
    try:
        o,t=proc.run(*map(int,a.split('_')));pickle.dump((o,t),open(f'out/{a}.pkl.t','wb'));os.replace(f'out/{a}.pkl.t',f'out/{a}.pkl')
    except Exception as e:
        print('FAIL',a,repr(e),flush=True);pickle.dump(([],[]),open(f'out/{a}.pkl','wb'))
print('end',len(glob.glob('out/*.pkl')))
