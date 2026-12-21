'use strict';
const $=s=>document.getElementById(s);
const E=JSON.parse($('evidence').textContent), M=E.models, fresh=E.version===2;
const sourceOrder=['historical','replica','external','transfer','validation'];
let panel=fresh?'validation':'historical',weight='deployed',clock='cpu';
let lang=location.hash==='#en'?'en':'es',selected=[],chosen=0;
const tr=(es,en)=>lang==='es'?es:en;
const fmt=(v,n=2)=>v.toLocaleString(tr('es-AR','en-US'),{minimumFractionDigits:n,maximumFractionDigits:n});
const pc=(v,n=2)=>fmt(v,n)+tr(' %','%');
const drop=(a,x)=>100*(a-x)/a;
const change=v=> (Math.abs(v)<.005?'':v>0?'−':'+')+pc(Math.abs(v));
const interval=a=>fmt(a[0])+'–'+pc(a[1]);
const labels={
 compare:['Comparación','Comparison'],library:['Colecciones','Collections'],method:['Método','Method'],
 test:['Compresión de audio','Audio compression'],set:['Muestra','Sample'],clock:['Tiempo','Time'],weight:['Peso del modelo','Model size'],
 dimension:['Costo por recurso','Resource'],reduction:['Cambio','Change'],scale:['Costo relativo a Meta','Cost relative to Meta'],
 libtitle:['El resultado en cada colección','Results by collection'],files:['Datos individuales','Track data'],
 inspect:['Pista por pista','Track by track'],download:['Bajar CSV','Save CSV'],
 account:['Peso del modelo','Model accounting'],weighttitle:['Qué se instala y qué se usa','Installed and active weights'],
 weighttext:['El modelo oficial trae 16 niveles. En esta configuración de 6 kb/s solo usa cuatro. DuoRVQ combina dos redes y guarda sus matrices en enteros de 8 bits. Elegí una fila para cambiar la comparación.','The official model ships with 16 levels and uses only four at 6 kb/s. DuoRVQ combines two networks and stores their matrices as 8-bit integers. Select a row to change the comparison.'],
 modelnote:['MB decimales. Los pesos instalados incluyen encabezados y escalas. El cálculo de cuatro niveles cuenta solo los tensores float32 del LM que entran en la operación. No hay una descarga oficial de ese tamaño en esta prueba. Las cifras excluyen la memoria de trabajo.','Decimal MB. Installed weights include headers and scales. The four-level estimate counts only the LM’s active float32 tensors. This estimate is hypothetical. Working memory is outside the comparison.'],
 methodtitle:['Cómo se midió','How we measured it'],methodlead:['Reproducir los resultados a partir de los registros no requiere música ni modelos. Para repetir las decodificaciones hacen falta los archivos autorizados y los pesos verificados.','Auditing the measurements requires neither music nor models. Decoding again requires authorized files and verified weights.'],
 verify:['Desde la raíz del repo','From the repository root'],copy:['Copiar','Copy'],
 paper:['Artículo · § 9','Paper · § 9'],supplement:['Suplemento · S11','Supplement · S11'],
 protocol:['Protocolo de tiempo','Playback protocol'],steps:['Reproducción','Reproduction'],
 offline:['Datos integrados · Funciona sin conexión','Embedded evidence · Works offline'],top:['Volver arriba ↑','Back to top ↑']
};
function nameOf(p){
 return ({historical:tr('Jamendo original','Original Jamendo'),replica:tr('Jamendo reservado','Reserved Jamendo'),external:'Pueblo Nuevo',transfer:'blocSonic',validation:tr('Validación conjunta','Validation library')})[p];
}
function budgets(){
 return {
  deployed:[tr('Predictor instalado','Installed predictor'),M.lm_bytes,M.ec6x_bytes,'MB',tr('Solo pesos en disco','Weights on disk')],
  base:[tr('Con EnCodec','With EnCodec'),M.shared_bytes+M.lm_bytes,M.shared_bytes+M.ec6x_bytes,'MB',tr('Incluye el modelo compartido','Includes the shared model')],
  params:[tr('Parámetros','Parameters'),M.lm_parameters,M.ec6x_parameters,'M',tr('Millones antes de cuantizar','Millions, before quantization')],
  active:[tr('LM de 4 niveles','Four-level LM'),M.lm_four_fp32_bytes,M.ec6x_bytes,'MB',tr('Estimación frente a EC6X instalado','Estimate vs. installed EC6X')]
 };
}
function select(id,items,value){
 const el=$(id);
 el.replaceChildren(...Object.entries(items).map(([v,label])=>new Option(label,v)));
 el.value=value;
}
function controls(){
 document.documentElement.lang=lang;
 document.querySelector('nav').setAttribute('aria-label',tr('Secciones','Sections'));
 document.querySelectorAll('[data-i]').forEach(el=>el.textContent=tr(...labels[el.dataset.i]));
 for(const l of ['en','es']) $(l).setAttribute('aria-pressed',lang===l);
 select('set',Object.fromEntries(sourceOrder.map(p=>[p,nameOf(p)+' · '+E.summary[p].bytes.n])),panel);
 select('clock',fresh?{cpu:'CPU',wall:tr('Transcurrido','Elapsed')}:{cpu:'CPU'},clock);
 $('clock').disabled=!fresh;
 select('weight',Object.fromEntries(Object.entries(budgets()).map(([k,v])=>[k,v[0]])),weight);
 $('prev').ariaLabel=tr('Pista anterior','Previous track');$('next').ariaLabel=tr('Pista siguiente','Next track');
 $('rank').ariaLabel=tr('Explorar las pistas','Browse the tracks');
 $('reveal').textContent=tr('Ver el desglose ↓','See breakdown ↓');
}
function costRow(title,desc,a,x,unit,precision=2){
 const start='<div class="metric row"><div><b>'+title+'</b><small>'+desc+'</small></div>';
 if(a==null)return start+'<div class="missing">'+tr('Sin cronometraje en la publicación original','Not timed in the original release')+'</div></div>';
 const v=drop(a,x),top=Math.max(a,x);
 const value=(brand,num,css)=>'<div class="value '+css+'"><em>'+brand+'</em>'+fmt(num,precision)+' <span>'+unit+'</span></div>';
 return start+value('Meta',a,'')+value('DuoRVQ',x,'duoval')+
 '<div class="bars" aria-hidden="true"><i style="--w:'+(a/top*100)+'%"></i><i style="--w:'+(x/top*100)+'%"></i></div><div class="saving '+(v<0?'loss':'')+'">'+change(v).replace('%','<span>%</span>')+'</div></div>';
}
function signal(data){
 const values=data.map(r=>drop(r.lm_bytes,r.ec6x_bytes));
 const m=Math.max(...values.map(Math.abs),1),w=460/data.length;
 const marks=values.map((g,i)=>{
  const y=54*Math.abs(g)/m;
  return '<path class="bar" style="--delay:'+Math.round(i*320/values.length)+'ms" d="M'+((i+.5)*w).toFixed(2)+' '+(60-y).toFixed(2)+'v'+(2*y).toFixed(2)+'" stroke="'+(g>=0?'var(--signal)':'var(--ink)')+'" stroke-width="'+Math.max(.85,.65*w).toFixed(2)+'"/>';
 });
 $('signal').innerHTML='<path d="M0 60H460" stroke="var(--line)"/>'+marks.join('');
 $('signal-caption').innerHTML='<span>'+tr('Ahorro en bytes por pista','File savings per track')+'</span><b>'+data.length+' '+tr('pistas','tracks')+' · '+tr('máx. ','max ')+pc(Math.max(...values),1)+'</b>';
}
function comparison(){
 const s=E.summary[panel], f=s.bytes, t=s[clock], w=budgets()[weight];
 const mean=fresh?'sum':'median';
 const a=t?t['lm_'+mean]/(fresh?t.n:1):null, x=t?t['ec6x_'+mean]/(fresh?t.n:1):null;
 const dn=tr('Media · ','Mean · ')+f.n+tr(' pistas',' tracks');
 const timeN=t?(fresh?tr('Media · ','Mean · '):tr('Mediana · ','Median · '))+t.n+tr(' pistas',' tracks'):'';
 const favor=[f.gain>0,w[1]>w[2]];if(t)favor.push(a>x);
 const n=favor.filter(Boolean).length;
 $('standfirst').textContent=tr('Medimos archivo, tiempo de decodificación y peso del predictor frente al modelo de lenguaje oficial de EnCodec. La salida de audio es idéntica.','We compare file size, decoding time and predictor size against the official EnCodec language model. Both systems deliver identical audio.');
 $('metrics').innerHTML=costRow(tr('Archivo','File size'),dn,f.lm_sum/f.n/1000,f.ec6x_sum/f.n/1000,'kB')+
  costRow(tr('Decodificación','Decoding'),timeN,a,x,'s')+costRow(w[0],w[4],w[1]/1e6,w[2]/1e6,w[3]);
 $('score').textContent=t?n+'/3':'—';
 $('verdict').textContent=!t?tr('Falta el tiempo de este grupo para comparar los tres costos.','Timing is missing for this group.'):
  n===3?tr('DuoRVQ gana en las tres dimensiones.','DuoRVQ wins on all three dimensions.'):
  tr('DuoRVQ tiene menor costo en '+n+' de tres dimensiones.','DuoRVQ has a lower cost in '+n+' out of three dimensions.');
 let scope=tr('Cada pista dura 180 s. ','Each track is 180 s. ');
 if(!fresh&&t)scope+=tr('Se midió la CPU en 12 de las 128 pistas. En las 12 bajaron tanto el tiempo como los bytes. ','CPU time was measured on 12 of 128 tracks. Both time and bytes fell on all 12. ');
 if(fresh)scope+=tr('Tiempo '+(clock==='cpu'?'de CPU':'transcurrido')+' con síntesis incluida, un hilo en '+E.chip+'. ','Single-thread '+(clock==='cpu'?'CPU':'elapsed')+' time through synthesis on '+E.chip+'. ');
 scope+=({
  deployed:tr('Se cuenta el predictor oficial completo de 16 niveles.','This counts the complete 16-level official predictor.'),
  base:tr('Cada lado suma los mismos '+fmt(M.shared_bytes/1e6)+' MB de EnCodec.','Both sides include the same '+fmt(M.shared_bytes/1e6)+' MB EnCodec checkpoint.'),
  params:tr('EC6X usa más parámetros y guarda los pesos con menor precisión.','EC6X uses more parameters and stores weights at lower precision.'),
  active:tr('Se contrasta el paquete de EC6X con una estimación de los tensores activos de Meta. Solo cambia la cuenta del peso.','This compares installed EC6X with an estimate of active Meta tensors. Only the weight accounting changes.')
 })[weight];
 $('scope').textContent=scope;
}
function collections(){
 const v=E.summary.validation.bytes;
 $('lib-note').textContent=tr('En las '+v.n+' pistas nuevas, los archivos pasaron de '+fmt(v.lm_sum/1e6)+' a '+fmt(v.ec6x_sum/1e6)+' MB. El ahorro conjunto fue del '+pc(v.gain)+'. Elegí una fila para ver los datos.','Across '+v.n+' new tracks, files shrank from '+fmt(v.lm_sum/1e6)+' to '+fmt(v.ec6x_sum/1e6)+' MB. The combined saving was '+pc(v.gain)+'. Select a row to view it.');
 const titles=lang==='es'?['Colección','Pistas','LM · MB','EC6X · MB','Ahorro','CPU ↓']:['Collection','Tracks','LM · MB','EC6X · MB','Saved','CPU ↓'];
 if(clock==='wall')titles[5]=tr('Reloj ↓','Wall ↓');
 $('matrix').innerHTML='<div class="tr th">'+titles.map(s=>'<span>'+s+'</span>').join('')+'</div>'+sourceOrder.map(k=>{
  const s=E.summary[k],f=s.bytes,t=s[clock];
  return '<button class="tr" data-set="'+k+'" aria-pressed="'+(k===panel)+'"><span>'+nameOf(k)+'</span><span>'+f.n+'</span><i>'+fmt(f.lm_sum/1e6)+'</i><i>'+fmt(f.ec6x_sum/1e6)+'</i><b>'+pc(f.gain)+'</b><i>'+(t?pc(fresh?t.gain:drop(t.lm_median,t.ec6x_median))+(fresh?'':'*'):'—')+'</i></button>';
 }).join('');
 const note=tr('El total de validación excluye Jamendo original y suma los bytes de las otras tres colecciones. ','Validation excludes original Jamendo and sums bytes over the remaining three sets. ')+
 (fresh?tr('El ahorro de tiempo compara las sumas de las primeras lecturas.','Time savings compare first-pass totals.'):tr('* La CPU original compara medianas de 12 pistas. Las otras colecciones se publicaron con tamaños únicamente.','* Original CPU compares medians for 12 tracks. Only storage was reported for the other panels.'));
 $('ci-note').textContent=note;
}
function modelTable(){
 const titles=tr(['Criterio','Meta','DuoRVQ','Cambio'],['Accounting','Meta','DuoRVQ','Change']);
 $('budgets').innerHTML='<div class="budget th">'+titles.map(x=>'<span>'+x+'</span>').join('')+'</div>'+
 Object.entries(budgets()).map(([k,[label,a,x,unit,desc]])=>{
  const str=n=>'<span>'+fmt(n/1e6)+' <i>'+unit+'</i></span>';
  return '<button class="budget" aria-pressed="'+(weight===k)+'" data-weight="'+k+'"><span>'+label+'<small>'+desc+'</small></span>'+str(a)+str(x)+'<b>'+change(drop(a,x))+'</b></button>';
 }).join('');
}
function plot(){
 const svg=$('plot'),W=svg.clientWidth,H=svg.clientHeight;
 if(!W||!selected.length)return;
 const gains=selected.map(r=>drop(r.lm_bytes,r.ec6x_bytes));
 const step=Math.max(5,Math.ceil(Math.max(...gains)/20)*5),hi=step*4,lo=Math.min(0,Math.floor(Math.min(...gains)/step)*step);
 const x=i=>45+(W-55)*(i+.5)/selected.length;
 const y=g=>17+(H-45)*(hi-g)/(hi-lo);
 const width=Math.max(1,Math.min((W-55)/gains.length*.77,12));
 const elem=(tag,atts,text='')=>'<'+tag+' '+atts+'>'+text+'</'+tag+'>';
 let out='';
 for(let t=lo;t<=hi;t+=step){
  out+=elem('path','d="M41 '+y(t)+'H'+(W-5)+'" stroke="var(--line)" stroke-width="0.85"');
  out+=elem('text','x="33" y="'+(y(t)+4)+'" text-anchor="end"',t+'%');
 }
 gains.forEach((g,i)=>{
  out+=elem('path','d="M'+x(i)+' '+y(0)+' V'+y(g)+'" stroke-width="'+width+'" stroke="'+(i===chosen?'var(--ink)':'var(--signal)')+'"');
 });
 const mean=E.summary[panel].bytes.gain;
 out+=elem('path','d="M41 '+y(mean)+'H'+(W-5)+'" stroke="var(--ink)" stroke-width="1.2" stroke-dasharray="4 4"');
 out+=elem('path','d="M'+x(chosen)+' 10V'+(H-23)+'" stroke="var(--ink)" stroke-width="1" opacity=".84"');
 out+=elem('circle','cx="'+x(chosen)+'" cy="'+y(gains[chosen])+'" r="4" fill="var(--ink)" stroke="var(--paper)" stroke-width="1.6"');
 out+=elem('text','x="45" y="'+(H-7)+'"',tr('Menor ahorro','Least saved'));
 out+=elem('text','x="'+(W-5)+'" y="'+(H-7)+'" text-anchor="end"',tr('Mayor ahorro','Most saved'));
 svg.innerHTML=out;
}
function inspect(i){
 chosen=Math.max(0,Math.min(selected.length-1,i));
 const item=selected[chosen],t=item['lm_'+clock],z=item['ec6x_'+clock];
 $('rank').value=chosen+1;
 $('rank').setAttribute('aria-valuetext',item.id+', '+pc(drop(item.lm_bytes,item.ec6x_bytes)));
 const col=(small,b,span,css='')=>'<div><small>'+small+'</small><b class="'+css+'">'+b+'</b><span>'+span+'</span></div>';
 $('track').innerHTML=col(tr('Pista ','Track ')+(chosen+1)+' / '+selected.length,item.id,nameOf(item.panel),'id')+
 col(tr('Archivo','File'),pc(drop(item.lm_bytes,item.ec6x_bytes)),fmt(item.lm_bytes,0)+' → '+fmt(item.ec6x_bytes,0)+' B')+
 col(clock==='cpu'?'CPU':tr('Transcurrido','Elapsed'),t?pc(drop(t,z)):'—',t?fmt(t)+' → '+fmt(z)+' s':tr('Sin medición original','No original timing'))+
 col(tr('Audio de EnCodec','EnCodec audio'),tr('Idéntico','Identical'),'float32 · 48 kHz');
 plot();
}
function details(){
 const historical=E.historical.cpu;
 const description=[
  [tr('Qué se conserva','What stays identical'),tr('Partimos de los mismos cuatro niveles de EnCodec a 48 kHz estéreo. El lector de EC6X recupera todos los índices y escalas. La síntesis produce exactamente las mismas muestras float32 que el lector de Meta. La primera codificación con EnCodec ya tiene pérdida respecto del máster.','The two systems start from the same four EnCodec levels at 48 kHz stereo. EC6X restores every index and scale. Synthesis yields exactly the same float32 samples as Meta’s reader. EnCodec’s initial encoding of the master is lossy.')],
  [tr('Qué cambia en DuoRVQ','What DuoRVQ changes'),tr('El perfil EC6X combina un predictor de ancho 320 con otro inicializado a partir del LM de Meta y ajustado con una corrección por nivel. Actualiza la mezcla con cada índice y codifica la pista en un flujo aritmético. La comparación incluye los cambios de predictor, adaptación y formato. No permite atribuir todo el ahorro al contexto del cuadro actual.','EC6X combines a width-320 predictor with a second predictor initialized from Meta’s LM and fine-tuned with a per-level correction. It updates its mixing weights for each index and codes a track as one arithmetic stream. The comparison includes changes in prediction, adaptation and framing. It cannot isolate the effect of within-frame context.')],
  [tr('Qué incluye el reloj','Inside the stopwatch'),tr('Los archivos y modelos ya están en memoria. Se mide la decodificación completa hasta la señal estéreo, con síntesis, en un hilo de CPU. Se excluyen la lectura del disco, la carga inicial, los controles externos de igualdad y la salida al parlante. En la prueba histórica de 12 pistas, las medianas fueron '+fmt(historical.lm_median)+' s con Meta y '+fmt(historical.ec6x_median)+' s con EC6X.','Models and files are in memory. We measure single-thread decoding through stereo waveform synthesis. The clock excludes disk reads, initial loading, external hash checks and speaker playback. In the historical 12-track benchmark, CPU medians were '+fmt(historical.lm_median)+' s with Meta and '+fmt(historical.ec6x_median)+' s with EC6X.')],
  [tr('Cómo se interpreta la ventaja de Pareto','Reading the Pareto result'),tr('El dominio entre dos sistemas exige que ninguno de los costos empeore y que al menos uno baje. Comparamos con el LM oficial de EnCodec 0.1.1 en CPU, implementado con Python y PyTorch. EC6X usa un lector nativo C++ y la misma síntesis. Otras precisiones, otro hardware o una implementación optimizada de Meta podrían cambiar el resultado. El estudio no establece la frontera global.','Pairwise Pareto dominance requires at least one lower cost and no higher costs. The reference is the official EnCodec 0.1.1 LM on CPU with Python and PyTorch. EC6X uses a native C++ reader and the same synthesis. Different precision, hardware or an optimized Meta implementation could change the result. This does not establish a global frontier.')],
  [tr('Por qué aparece también un 12,66 %','Why the paper also reports 12.66%'),tr('EC6P era el perfil primario del primer estudio y ahorró 12,66 % en Jamendo original. Elegimos el perfil secundario EC6X tras observar su 14,46 %. Fijamos su protocolo de validación antes de medir los tamaños en las otras colecciones. Solo el intervalo ajustado de Jamendo reservado incluyó el 14,46 %.','EC6P was the original primary profile. It saved 12.66% on original Jamendo. We selected the secondary EC6X profile after observing 14.46%, then fixed the storage protocol before scoring the other panels. Only the adjusted interval for reserved Jamendo included 14.46%.')]
 ];
 $('notes').replaceChildren(...description.map(([title,body])=>{
  const el=document.createElement('details'),s=document.createElement('summary'),p=document.createElement('p');
  s.textContent=title;p.textContent=body;el.append(s,p);return el;
 }));
}
function update(){
 controls();comparison();collections();modelTable();details();
 const current=E.records.filter(r=>panel==='validation'?r.panel!=='historical':r.panel===panel);
 signal(current);
 selected=current.slice().sort((a,b)=>drop(a.lm_bytes,a.ec6x_bytes)-drop(b.lm_bytes,b.ec6x_bytes));
 const f=E.summary[panel].bytes;
 $('plot-set').textContent=nameOf(panel)+' · '+selected.length;
 $('chart-note').textContent=tr('Cada barra muestra el ahorro de una pista frente a Meta. La línea punteada marca el ahorro agregado ('+pc(f.gain)+'). Mové el cursor o usá las flechas para consultar cada archivo.','Each bar shows one track’s saving against Meta. The dashed line marks total savings ('+pc(f.gain)+'). Move the pointer or use the arrow keys to inspect a file.');
 $('rank').max=selected.length;inspect(Math.floor(selected.length/2));
}
function focusComparison(){
 const section=$('costs');
 if(section.getBoundingClientRect().top<0)section.scrollIntoView({block:'start'});
}
$('set').onchange=e=>{panel=e.target.value;update()};
$('weight').onchange=e=>{weight=e.target.value;update()};
$('clock').onchange=e=>{clock=e.target.value;update()};
$('matrix').onclick=e=>{const el=e.target.closest('button');if(el){panel=el.dataset.set;update();focusComparison()}};
$('budgets').onclick=e=>{const el=e.target.closest('button');if(el){weight=el.dataset.weight;update();focusComparison()}};
$('en').onclick=()=>{lang='en';update()};
$('es').onclick=()=>{lang='es';update()};
$('prev').onclick=()=>inspect(chosen-1);
$('next').onclick=()=>inspect(chosen+1);
$('rank').oninput=e=>inspect(Number(e.target.value)-1);
function pointer(e){
 const r=$('plot').getBoundingClientRect();
 const rank=Math.floor((e.clientX-r.left-45)/(r.width-55)*selected.length);
 if(rank!==chosen)inspect(rank);
}
$('plot').onpointermove=pointer;$('plot').onclick=pointer;
$('csv').onclick=()=>{
 const names=['panel','id','artist','lm_bytes','ec6x_bytes','bytes_saved_pct','lm_cpu_s','ec6x_cpu_s','lm_wall_s','ec6x_wall_s'];
 const cells=selected.map(r=>[r.panel,r.id,r.artist,r.lm_bytes,r.ec6x_bytes,drop(r.lm_bytes,r.ec6x_bytes).toFixed(6),r.lm_cpu,r.ec6x_cpu,r.lm_wall,r.ec6x_wall]);
 const raw=[names,...cells].map(row=>row.join(',')).join('\r\n')+'\r\n';
 const url=URL.createObjectURL(new Blob([raw],{type:'text/csv;charset=utf-8'})),a=document.createElement('a');
 a.href=url;a.download='DuoRVQ-'+panel+'.csv';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),2000);
};
$('copy').onclick=async()=>{
 const text=$('command').textContent;
 try{await navigator.clipboard.writeText(text);$('copy').textContent=tr('Copiado','Copied')}
 catch{const r=document.createRange(),s=getSelection();r.selectNodeContents($('command'));s.removeAllRanges();s.addRange(r);$('copy').textContent=tr('Ctrl+C','Ctrl+C')}
 setTimeout(()=>$('copy').textContent=tr(...labels.copy),1900);
};
window.addEventListener('resize',plot);
let previouslyOpen=[];
window.addEventListener('beforeprint',()=>{previouslyOpen=[...document.querySelectorAll('details[open]')];document.querySelectorAll('details').forEach(t=>t.open=true);plot()});
window.addEventListener('afterprint',()=>{document.querySelectorAll('details').forEach(t=>t.open=previouslyOpen.includes(t));plot()});
update();
