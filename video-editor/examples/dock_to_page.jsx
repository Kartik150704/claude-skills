// Worked example: Mac desktop, fast Dock hover, click opens a page, focus on one button.
// Run: effectcraft-cli script dock_to_page.jsx BASE.ecproj --save-as OUT.ecproj
// It adds the comp "Mac Screen" to a project that already has "Final Video" and "Earth Journey".
// For a project without them, delete everything from "main timeline" down and the lines that use main, earth or ej.
// ---- change these
var F="/full/path/to/footage/";
var HANDLE="your.handle", NAME_LINE="Your Name", BIO1="Bio line 1", BIO2="Bio line 2", AVATAR="ig-avatar.png";
// DIVE1, DIVE2: frames in the two dive shots. 978: frame where the dive starts in the main video.
// CP: cursor path [time, x, y]. K: camera path.
// ----
var p=app.project, FR=30, D=240/FR, DIVE1=45, DIVE2=75, MAC=(978+DIVE1+DIVE2)/FR, CUT=978/FR;
function comp(n){for(var i=1;i<=p.numItems;i++){var q=p.item(i); if(q.layers&&q.name==n) return q;}}
var main=comp('Final Video'), earth=comp('Earth Journey');
var c=p.items.addComp('Mac Screen',1920,1080,1,D,FR); c.motionBlur=true;
function imp(n){return p.importFile(new ImportOptions(new File(F+n)));}
function T(l,n){return l.property('ADBE Transform Group').property('ADBE '+n);}
function put(l,name,pos,sc){ l.name=name; l.threeDLayer=true; l.motionBlur=true; T(l,'Position').setValue(pos); T(l,'Scale').setValue([sc,sc,sc]); return l; }
function layer(f,name,pos,sc){ return put(c.layers.add(imp(f)),name,pos,sc); }
function pchip(pts,k,t,v0){ var n=pts.length,i,h=[],s=[],m=[]; for(i=0;i<n-1;i++){h[i]=pts[i+1][0]-pts[i][0]; s[i]=(pts[i+1][k]-pts[i][k])/h[i];}
 m[0]=v0||0;m[n-1]=0; for(i=1;i<n-1;i++){ if(s[i-1]*s[i]<=0) m[i]=0; else {var a=2*h[i]+h[i-1],b=h[i]+2*h[i-1]; m[i]=(a+b)/(a/s[i-1]+b/s[i]);}}
 if(t<=pts[0][0]) return pts[0][k]; if(t>=pts[n-1][0]) return pts[n-1][k];
 for(i=0;t>pts[i+1][0];i++); var u=(t-pts[i][0])/h[i],u2=u*u,u3=u2*u; return (2*u3-3*u2+1)*pts[i][k]+(u3-2*u2+u)*h[i]*m[i]+(-2*u3+3*u2)*pts[i+1][k]+(u3-u2)*h[i]*m[i+1]; }
function bake(pr,fn){ for(var f=0;f<=D*FR;f++) pr.setValueAtTime(f/FR,fn(f/FR)); for(var k=1;k<=pr.numKeys;k++){ pr.setInterpolationTypeAtKey(k,KeyframeInterpolationType.LINEAR,KeyframeInterpolationType.LINEAR); pr.setSpatialTangentsAtKey(k,[0,0,0],[0,0,0]); } }
// desktop
layer('Grid Magenta.png','Wallpaper',[960,540,0],38);
layer('menubar-finder.png','Menu bar',[960,17,0],25);
var ej=main.layer('Earth Journey');
// dock
var names=['finder','apps','safari','messages','maps','photos','calendar','notes','effectcraft','vectorcraft','blender','instagram','appstore','settings','trash'], X=[]; for(var i=0;i<15;i++) X.push(i<14?388+80*i:1532);
var H="var cur=thisComp.layer('Cursor').transform.position; var k=Math.max(0,Math.min(1,(cur[1]-955)/45)); var X=["+X.join(',')+"]; function m(b){var d=(cur[0]-b)/72; return 1+0.7*k*Math.exp(-d*d);} ";
function shift(x){return "var s=0; for(var i=0;i<15;i++){ if(X[i]<"+x+") s+=33*(m(X[i])-1); if(X[i]>"+x+") s-=33*(m(X[i])-1); } ";}
var bar=layer('dockbar.png','Dock bar',[960,1028,0],25); T(bar,'Scale').expression=H+"var e=0; for(var i=0;i<15;i++) e+=66*(m(X[i])-1); [25*(1240+e)/1240,25,25]";
var dv=c.layers.addSolid([1,1,1],'Dock divider',2,58,1,D); put(dv,'Dock divider',[1480,1028,0],100); T(dv,'Opacity').setValue(35); T(dv,'Position').expression=H+shift(1480)+"[1480+s,1028,0]";
var run={finder:1,safari:1,effectcraft:1,vectorcraft:1,blender:1,instagram:1};
for(var i=0;i<15;i++){ var n=names[i],x=X[i];
 if(run[n]){ var dt=layer('dot.png',n+' dot',[x,1067,0],7.5); T(dt,'Position').expression=H+shift(x)+"["+x+"+s,1067,0]"; }
 var b=i==14?15.5:8.01, ic=layer(n+'.png',n+' icon',[x,1028,0],b);
 var hop=i==11?"var u=time-2.5,h=(u>0&&u<.8)?(u<.4?30:12)*Math.abs(Math.sin(Math.PI*u/.4)):0; ":"var h=0; ";
 T(ic,'Scale').expression=H+"var v="+b+"*m("+x+"); [v,v,v]"; T(ic,'Position').expression=H+hop+shift(x)+"["+x+"+s,1061-33*m("+x+")-h,0]";
}
for(var i=8;i<12;i++){ var x=X[i], tp=layer('tip-'+names[i]+'.png',names[i]+' tooltip',[x,930,0],14.5);
 T(tp,'Position').expression=H+shift(x)+"["+x+"+s,1061-66*m("+x+")-19,0]"; T(tp,'Opacity').expression="var c=thisComp.layer('Cursor').transform.position; (Math.abs(c[0]-"+x+")<40&&c[1]>985)?100:0"; }
// ---- page opens out of the icon
function ek(pr,arr,inf){ for(var i=0;i<arr.length;i++) pr.setValueAtTime(arr[i][0],arr[i][1]); for(var k=1;k<=pr.numKeys;k++){ pr.setInterpolationTypeAtKey(k,KeyframeInterpolationType.BEZIER,KeyframeInterpolationType.BEZIER); var n=1,e=[]; try{ if(pr.matchName.indexOf('Scale')>=0) n=3; }catch(x){} for(var j=0;j<n;j++) e.push(new KeyframeEase(0,inf||60)); pr.setTemporalEaseAtKey(k,e,e); try{pr.setSpatialTangentsAtKey(k,[0,0,0],[0,0,0]);}catch(x){} } }
var bn=c.layers.addNull(D); bn.name='INSTAGRAM WINDOW (move or scale this)'; bn.threeDLayer=true; T(bn,'Anchor Point').setValue([0,0,0]);
ek(T(bn,'Position'),[[2.62,[1268,1010,0]],[3.24,[960,500,0]]],70); ek(T(bn,'Scale'),[[2.62,[2,2,2]],[3.24,[101.5,101.5,101.5]],[3.42,[100,100,100]]],70);
function place3(l,x,y,sc){ l.threeDLayer=true; l.motionBlur=true; l.parent=bn; T(l,'Position').setValue([x-750,y-430,0]); T(l,'Scale').setValue([sc,sc,sc]); return l; }
function kid(f,name,x,y,sc){ var l=c.layers.add(imp(f)); l.name=name; return place3(l,x,y,sc); }
function show(l){ flip(l,0,100,2.633); }
var HOLD=KeyframeInterpolationType.HOLD; function flip(l,a,b,t){ var o=T(l,'Opacity'); o.setValueAtTime(0,a); o.setValueAtTime(t,b); for(var k=1;k<=o.numKeys;k++) o.setInterpolationTypeAtKey(k,HOLD,HOLD); }
var q3=function(v){return [v,v,v];};
function soft(l,v){ var b=l.property('ADBE Effect Parade').addProperty('ADBE Gaussian Blur 2'); b.name='Out of focus'; ek(b.property(1),[[3.35,0],[4.15,v]]); return l; }
var pg=kid('ig-window.png','Instagram page',750,430,33.333); show(pg); soft(pg,34); show(kid(AVATAR,'Profile picture',425,190,21));
function txt(str,size,x,y,name,col,mid){ var l=c.layers.addText(str), pr=l.property('ADBE Text Properties').property('ADBE Text Document'), d=pr.value; d.font='GeneralSans-Semibold'; d.fontSize=size; d.fillColor=col||[.95,.96,.97]; d.applyFill=true; d.justification=mid?ParagraphJustification.CENTER_JUSTIFY:ParagraphJustification.LEFT_JUSTIFY; pr.setValue(d); l.name=name; place3(l,x,y,100); show(l); return l; }
soft(txt('instagram.com/'+HANDLE,16,750,33,'Web address',[.80,.81,.84],true),10);
var hd=txt(HANDLE,31,583,140,'Instagram handle'), hp=hd.property('ADBE Text Properties').property('ADBE Text Document'), hv=hp.value; hv.font='HelveticaNeue-Bold'; hp.setValue(hv);
soft(txt(NAME_LINE,17,583,250,'Name and numbers'),10); soft(txt(BIO1,17,583,280,'Bio line 1'),10); soft(txt(BIO2,17,583,306,'Bio line 2'),10);
var G=[[478,527],[786,527],[1094,527],[478,772],[786,772],[1094,772]];
for(var i=5;i>=0;i--){ var po=kid('post-'+(i+1)+'.png','Post '+(i+1),G[i][0],G[i][1],33.333), t=2.86+i*.06; soft(po,42); ek(T(po,'Opacity'),[[t,0],[t+.22,100]]); if(i==0) ek(T(po,'Scale'),[[t,q3(28)],[t+.3,q3(33.333)]]); else ek(T(po,'Scale'),[[t,q3(28)],[t+.3,q3(33.333)]]); }
var f1=kid('ig-follow.png','Follow button',682,192,16.667), f2=kid('ig-following.png','Following button',682,192,16.667);
flip(f1,0,100,2.633); T(f1,'Opacity').setValueAtTime(5.0333,0); var fo=T(f1,'Opacity'); fo.setInterpolationTypeAtKey(fo.numKeys,HOLD,HOLD); flip(f2,0,100,5.0333);
ek(T(f1,'Scale'),[[4.5,q3(16.667)],[4.75,q3(17.8)],[4.9,q3(17.8)],[5.0,q3(15)]]); ek(T(f2,'Scale'),[[5.0333,q3(15)],[5.18,q3(18.4)],[5.36,q3(16.667)]]);
var HT=[[-78,-120,9,-14],[-30,-175,13,8],[22,-140,8,-6],[64,-185,11,15],[100,-110,7,-10]];
for(var i=0;i<5;i++){ var h=HT[i], hl=kid('ig-heart.png','Heart '+(i+1),682+h[0]*.4,186,h[2]), t=5.05+i*.05; ek(T(hl,'Position'),[[t,[682+h[0]*.4-750,186-430,0]],[t+.95,[682+h[0]-750,186+h[1]-430,0]]],45); ek(T(hl,'Scale'),[[t,q3(0)],[t+.25,q3(h[2]*2)],[t+.95,q3(h[2]*1.6)]]); ek(T(hl,'Opacity'),[[0,0],[t,0],[t+.08,100],[t+.55,100],[t+.95,0]]); T(hl,'Rotate Z').setValue(h[3]); }
var CP=[[0.1,1330,640],[1.05,1012,962],[1.25,1024,1032],[1.55,1108,1036],[1.85,1188,1036],[2.2,1262,1036],[2.6,1270,1036],[3.3,1170,720],[4.0,1010,430],[4.7,918,274],[5.3,918,274],[6.3,1120,372],[D,1135,385]];
var cu=layer('cursor.png','Cursor',[1330,640,0],7.4); T(cu,'Anchor Point').setValue([90,62,0]); bake(T(cu,'Position'),function(t){return [pchip(CP,1,t),pchip(CP,2,t),0];});
ek(T(cu,'Scale'),[[2.33,q3(7.4)],[2.42,q3(6)],[2.55,q3(7.4)],[3.3,q3(12)],[4.7,q3(9)],[4.9,q3(9)],[5.0,q3(7.2)],[5.15,q3(9)]]); T(cu,'Opacity').setValueAtTime(0.1,0); T(cu,'Opacity').setValueAtTime(0.4,100);
// camera: one unbroken path  [time, look x, look y, log distance, sideways lean]
function L(v){return Math.log(v);}
var K=[[0,960,540,L(2666),0],[1.05,1010,957,L(650),-70],[1.55,1108,955,L(600),0],[1.95,1200,956,L(620),50],[2.4,1262,956,L(640),40],[3.2,985,515,L(2330),0],[4.95,925,300,L(1080),0],[6.0,895,312,L(1130),0],[D,890,300,L(1040),0]], VZ=-0.9;
var cam=c.layers.addCamera('Camera',[960,540]); cam.property('ADBE Camera Options Group').property('ADBE Camera Zoom').setValue(2666);
bake(T(cam,'Position'),function(t){return [pchip(K,1,t)+pchip(K,4,t),pchip(K,2,t),-Math.exp(pchip(K,3,t,VZ))];});
bake(cam.property('ADBE Transform Group').property('ADBE Anchor Point'),function(t){return [pchip(K,1,t),pchip(K,2,t),0];});
function snd(cc,f,at,db,name){ var l=cc.layers.add(imp(f)); l.name=name; l.startTime=Math.round(at*FR)/FR; var lv=l.property('ADBE Audio Group').property('ADBE Audio Levels'); if(db instanceof Array) for(var i=0;i<db.length;i++) lv.setValueAtTime(db[i][0],[db[i][1],db[i][1]]); else lv.setValue([db,db]); return l; }
snd(c,'voice-ending.mp3',1.0,3,'Sound Voice ending'); snd(c,'camera-whoosh.mp3',0.2,-11,'Sound Dive'); 
var th=[988,1068,1148,1228],hi=0; for(var f=30;f<80&&hi<4;f++) if(pchip(CP,1,f/FR)>=th[hi]&&pchip(CP,2,f/FR)>985){ snd(c,'word-tick.mp3',f/FR,-9,'Sound Hover '+(hi+1)); writeLn('hover '+f/FR); hi++; }
snd(c,'mouse-click.mp3',2.22,-3,'Sound Click Instagram'); snd(c,'camera-whoosh.mp3',2.55,-9,'Sound Page opens'); snd(c,'landing.mp3',3.1,-16,'Sound Page lands'); snd(c,'camera-whoosh.mp3',4.05,-15,'Sound Zoom to Follow'); snd(c,'mouse-click.mp3',4.8,0,'Sound Click Follow'); snd(c,'message-sent.mp3',5.05,-9,'Sound Followed'); 
// main timeline
var END=MAC+D; main.duration=END;
var op=T(ej,'Opacity'); for(var k=op.numKeys;k>=1;k--) if(op.keyTime(k)>30) op.removeKey(k); ej.outPoint=CUT;
var V={exists:true};
if(V.exists){
 var d1=main.layers.add(imp('dive-1-space.mp4')); d1.name='Dive 1 - space to New York'; d1.startTime=CUT; ej.outPoint=CUT+.3; var dk=T(d1,'Opacity'); dk.setValueAtTime(CUT,0); dk.setValueAtTime(CUT+.24,100); var dp=T(d1,'Position'); dp.setValueAtTime(CUT,[961,544.5]); dp.setValueAtTime(CUT+.6,[960,540]);
 var ml=main.layers.add(c); ml.name='Mac Screen'; ml.startTime=MAC; T(ml,'Opacity').setValueAtTime(END-.25,100); T(ml,'Opacity').setValueAtTime(END-1/FR,0);
 var d2=main.layers.add(imp('dive-2-city.mp4')); d2.name='Dive 2 - city to computer'; d2.startTime=CUT+DIVE1/FR;
 var w=main.layers.addSolid([0.93,0.95,0.98],'Cloud white',1920,1080,1,END); var t0=CUT+DIVE1/FR; w.inPoint=t0-.3; w.outPoint=t0+.4; var wo=T(w,'Opacity'); wo.setValueAtTime(t0-.2,0); wo.setValueAtTime(t0-.03,100); wo.setValueAtTime(t0+.03,100); wo.setValueAtTime(t0+.3,0);
 // the closing title rides on into the dive and fades
 ['End line 1','End line 2','End distance'].forEach(function(n){ var o=earth.layer(n); o.copyToComp(main); var q=main.layer(n); q.moveToBeginning(); q.startTime=q.startTime+CUT-15.4612; q.inPoint=CUT; q.outPoint=CUT+.5; var oo=T(q,'Opacity'); for(var k=oo.numKeys;k>=1;k--) oo.removeKey(k); oo.setValueAtTime(CUT+.1,100); oo.setValueAtTime(CUT+.45,0); });
 snd(main,'space-zoom.mp3',CUT+.1,-3,'Sound Dive to Earth'); snd(main,'camera-whoosh.mp3',CUT+1.15,-5,'Sound Through clouds'); snd(main,'space-zoom.mp3',CUT+1.7,-6,'Sound Into the city');
}
snd(main,'bg-song.mp3',9.9,[[9.9,-40],[10.9,-15],[12.8,-15],[13.3,-8],[22.9,-8],[23.3,-16],[26.4,-16],[26.9,-8],[MAC+.6,-8],[MAC+.95,-16],[MAC+6.6,-16],[MAC+7.0,-9],[END-.9,-9],[END-.05,-45]],'Sound Music (your bg-song)');
writeLn('MAC '+MAC+' END '+main.duration);
