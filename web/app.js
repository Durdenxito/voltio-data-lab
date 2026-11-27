const $=id=>document.getElementById(id), svgNS='http://www.w3.org/2000/svg';
const colors=['#729d4d','#5989a7'];
const aliases={Peru:'Perú',Chile:'Chile',Brazil:'Brasil',Argentina:'Argentina',Colombia:'Colombia',Ecuador:'Ecuador',Mexico:'México',Spain:'España','United States':'Estados Unidos'};
const name=c=>aliases[c]||c;
const format=(value,decimals=1)=>value==null?'Sin dato':new Intl.NumberFormat('es-PE',{maximumFractionDigits:decimals}).format(value);
const add=(tag,attrs={},text)=>{const el=document.createElementNS(svgNS,tag);for(const[k,v]of Object.entries(attrs))el.setAttribute(k,v);if(text!==undefined)el.textContent=text;return el;};
let data,manifest,quality;
function render(){
 const country=$('country').value;if($('compare').value===country)$('compare').value='none';
 const comparison=$('compare').value,year=Number($('year').value),metric=$('metric').value;
 if(Number($('period').value)>year)$('period').value='1990';
 const start=Number($('period').value),selected=data.rows.find(r=>r.iso===country&&r.year===year);
 for(const m of ['generation','renewables','perCapita','carbon'])$('kpi-'+m).textContent=format(selected?.[m],m==='perCapita'||m==='carbon'?0:1)+(m==='renewables'&&selected?.[m]!=null?' %':'');
 $('renewable-bar').hidden=selected?.renewables==null;$('renewable-bar').value=selected?.renewables??0;
 const first=data.countries.find(c=>c.iso===country);$('chart-title').textContent=data.metrics[metric].label;
 $('chart-description').textContent=`${name(first.name)} · ${start}–${year} · ${data.metrics[metric].unit}`;
 const series=[country,...comparison==='none'?[]:[comparison]].map(iso=>({iso,rows:data.rows.filter(r=>r.iso===iso&&r.year>=start&&r.year<=year)}));
 $('legend').replaceChildren(...series.map((s,i)=>{const node=document.createElement('span');node.className='legend-item';const dot=document.createElement('span');dot.className='legend-color';dot.append(add('svg',{width:10,height:10},undefined));dot.firstChild.append(add('circle',{cx:5,cy:5,r:4,fill:colors[i]}));node.append(dot,document.createTextNode(name(data.countries.find(c=>c.iso===s.iso).name)));return node;}));
 const width=Math.max(300,$('chart').clientWidth),height=width<500?240:300,left=54,right=16,top=20,bottom=40;
 const points=series.flatMap(s=>s.rows.map(r=>r[metric]).filter(v=>v!=null));
 if(!points.length){$('chart').textContent='No hay observaciones disponibles para este indicador y período.';return;}
 const max=Math.max(...points,1)*1.12,x=y=>left+(y-start)/Math.max(1,year-start)*(width-left-right),y=v=>height-bottom-v/max*(height-top-bottom);
 const svg=add('svg',{viewBox:`0 0 ${width} ${height}`,role:'img','aria-label':`${data.metrics[metric].label}: ${name(first.name)}${comparison==='none'?'':' y '+name(data.countries.find(c=>c.iso===comparison).name)}, ${start} a ${year}. Valores en ${data.metrics[metric].unit}.`});
 for(let i=0;i<=4;i++){const val=max*i/4,py=y(val);svg.append(add('line',{x1:left,y1:py,x2:width-right,y2:py,stroke:'#e5ebee','stroke-dasharray':i?'3 5':'none'}),add('text',{x:left-10,y:py+4,'text-anchor':'end',fill:'#69808e','font-size':11},format(val,max>100?0:1)));}
 const ticks=year===start?[start]:[start,Math.round(start+(year-start)/2),year];
 for(const tick of [...new Set(ticks)])svg.append(add('text',{x:x(tick),y:height-13,'text-anchor':'middle',fill:'#69808e','font-size':12},tick));
 series.forEach((s,i)=>{let segment=[],last;
  const finish=()=>{if(segment.length>1)svg.append(add('polyline',{points:segment.map(p=>p.join(',')).join(' '),fill:'none',stroke:colors[i],'stroke-width':2.8,'stroke-linejoin':'round'}));else if(segment.length)svg.append(add('circle',{cx:segment[0][0],cy:segment[0][1],r:3,fill:colors[i]}));segment=[];};
  for(const row of s.rows){if(row[metric]==null){finish();last=row.year;continue;}if(last!=null&&row.year-last>1)finish();segment.push([x(row.year),y(row[metric])]);last=row.year;}finish();
 });$('chart').replaceChildren(svg);
}
$('export').addEventListener('click',()=>{
 const metric=$('metric').value,isos=[$('country').value,$('compare').value];
 const rows=data.rows.filter(r=>isos.includes(r.iso)&&r.year>=Number($('period').value)&&r.year<=Number($('year').value));
 const cell=v=>'"'+String(v??'').replaceAll('"','""')+'"';
 const csv='\uFEFFiso,country,year,'+metric+'\r\n'+rows.map(r=>[r.iso,r.country,r.year,r[metric]].map(cell).join(',')).join('\r\n');
 const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'})),a=document.createElement('a');a.href=url;a.download='voltio-comparacion.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
});
try{
 [data,manifest,quality]=await Promise.all(['gold.json','manifest.json','quality.json'].map(async file=>{const response=await fetch('./data/'+file);if(!response.ok)throw Error('Datos no disponibles');return response.json();}));
 if(data.schemaVersion!==1||quality.status!=='passed')throw Error('Versión o validación no disponible');
 $('compare').add(new Option('Sin comparación','none'));
 for(const c of data.countries){$('country').add(new Option(name(c.name),c.iso));$('compare').add(new Option(name(c.name),c.iso));}
 $('country').value='PER';$('compare').value='CHL';
 for(let y=manifest.years[1];y>=1990;y--)$('year').add(new Option(String(y),String(y)));
 $('countries-count').textContent=format(quality.countries,0);$('rows-count').textContent=format(quality.silver_rows,0);$('source-hash').textContent=manifest.source_sha256;
 $('source-date').textContent='Extracción del origen: '+new Intl.DateTimeFormat('es-PE',{dateStyle:'long',timeStyle:'short',timeZone:'America/Lima'}).format(new Date(manifest.extracted_at))+'. Último año incluido: '+manifest.years[1]+'.';
 $('null-note').textContent='Valores ausentes en el conjunto completo: '+Object.entries(quality.nulls).map(([key,count])=>data.metrics[key].label+': '+format(count,0)).join('; ')+'.';
 for(const id of ['country','compare','year','metric','period'])$(id).addEventListener('change',render);
 $('app').hidden=false;render();let resize;window.addEventListener('resize',()=>{clearTimeout(resize);resize=setTimeout(render,120);});
}catch(error){$('load-error').hidden=false;console.error(error);}
