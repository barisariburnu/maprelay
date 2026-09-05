import * as maplibregl from './vendor/maplibre-gl.mjs';
const $ = id => document.getElementById(id);
let map, options;
async function api(url, body) {
  const response = await fetch(url, body ? {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)} : {});
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Invalid request. Check the selected region.');
  return data;
}
function bounds() { return ['west','south','east','north'].map(id => Number($(id).value)); }
function setBounds(values) { ['west','south','east','north'].forEach((id,i) => $(id).value=values[i].toFixed(5)); drawRegion(); }
function drawRegion() {
  if (!map?.getSource('export-region')) return;
  const [w,s,e,n]=bounds();
  map.getSource('export-region').setData({type:'Feature',properties:{},geometry:{type:'Polygon',coordinates:[[[w,s],[e,s],[e,n],[w,n],[w,s]]]}});
}
function addRegion() {
  if (!map.getSource('export-region')) {
    map.addSource('export-region',{type:'geojson',data:{type:'FeatureCollection',features:[]}});
    map.addLayer({id:'export-region-line',type:'line',source:'export-region',paint:{'line-color':'#5cceb3','line-width':2,'line-dasharray':[3,2]}});
  }
  drawRegion();
}
async function init() {
  try {
    const [themes, exports] = await Promise.all([api('/themes'),api('/exports/options')]); options=exports;
    for (const theme of themes.themes.filter(t => exports.themes.includes(t.key))) {
      const option = new Option(theme.name,theme.key); $('theme').add(option);
    }
    $('theme').value=exports.themes.includes(themes.default)?themes.default:exports.themes[0];
    for(const name of exports.layers) {
      const label=document.createElement('label'),input=document.createElement('input');
      input.type='checkbox';input.value=name;input.checked=true;label.append(input,document.createTextNode(name.replaceAll('_',' ')));$('layers').append(label);
    }
    $('coverage').textContent=exports.layers.length+' prepared layers · regional snapshot';
    map=window.map=new maplibregl.Map({container:'map',style:'/styles/'+$('theme').value+'.json',bounds:exports.bounds,fitBoundsOptions:{padding:50},maxZoom:18,attributionControl:true});
    map.addControl(new maplibregl.NavigationControl(),'top-right');
    map.on('style.load',addRegion);
    map.on('error',event => {$('map-note').textContent='Map preview issue: '+event.error.message;});
    setBounds(exports.bounds);
    $('theme').onchange=()=>map.setStyle('/styles/'+$('theme').value+'.json');
    $('use-view').onclick=()=>{const b=map.getBounds();setBounds([b.getWest(),b.getSouth(),b.getEast(),b.getNorth()]);};
    $('fit-region').onclick=()=>map.fitBounds(bounds(),{padding:50});
    document.querySelectorAll('.bounds input').forEach(input=>input.addEventListener('change',drawRegion));
    $('export').disabled=!exports.layers.length;
    $('status').textContent='Ready. Select a region and download a portable publication package.';
  } catch(error) {$('status').textContent=error.message;}
}
$('export-form').onsubmit=async event=>{
  event.preventDefault();$('export').disabled=true;$('download').hidden=true;
  try{
    const selected=[...document.querySelectorAll('#layers input:checked')].map(input=>input.value);
    const job=await api('/exports',{theme:$('theme').value,bbox:bounds(),layers:selected});
    while(true){
      const state=await api('/exports/'+job.id);$('status').textContent=state.message;
      if(state.status==='failed')throw new Error(state.message);
      if(state.status==='completed'){
        $('download').href=state.download_url;$('download').hidden=false;
        const count=state.manifest.layers.reduce((sum,layer)=>sum+layer.feature_count,0);
        $('status').textContent=`Package ready · ${count.toLocaleString()} features · ${(state.size_bytes/1048576).toFixed(1)} MB\n${state.manifest.layers.length} layers, SLD styles and publication instructions.`;
        break;
      }
      await new Promise(resolve=>setTimeout(resolve,1000));
    }
  }catch(error){$('status').textContent=error.message;}finally{$('export').disabled=false;}
};
init();
