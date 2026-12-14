const el = id => document.getElementById(id);
let files = [], busy = false;
const limit = 16 * 1024 * 1024 - 4096;
function warn(message='') {
  el('warning').textContent = message;
  el('warning').hidden = !message;
}
function render() {
  const preview = el('preview');
  preview.querySelectorAll('img').forEach(img => URL.revokeObjectURL(img.src));
  preview.replaceChildren();
  files.forEach((file,i) => {
    const row = document.createElement('div'), image = new Image(), name = document.createElement('span'), remove = document.createElement('button');
    image.src = URL.createObjectURL(file);
    image.alt = '';
    name.textContent = file.name;
    remove.textContent = 'Kaldır';
    remove.setAttribute('aria-label',file.name+' dosyasını kaldır');
    remove.onclick = () => { files.splice(i,1); warn(); render(); };
    row.append(image,name,remove);
    preview.append(row);
  });
  el('analyze').disabled = !files.length || busy;
  el('analyze').textContent = files.length ? files.length+' fotoğrafı analiz et →' : 'Analiz et →';
}
function add(list) {
  if (busy || !list.length) return;
  const next = [...files,...list];
  if (next.some(f=>!(/\.(png|jpe?g)$/i.test(f.name)))) return warn('Sadece JPG ve PNG fotoğrafları seçebilirsin.');
  if (next.reduce((n,f)=>n+f.size,0)>limit) return warn('Toplam boyut 16 MB sınırını aşıyor. Daha küçük fotoğraflar seç.');
  files = next; warn(); render();
}
el('drop').onclick = () => el('files').click();
el('files').onchange = e => {add(e.target.files); e.target.value='';};
el('drop').ondragover = e => { e.preventDefault(); el('drop').classList.add('over'); };
el('drop').ondragleave = () => el('drop').classList.remove('over');
el('drop').ondrop = e => {e.preventDefault(); el('drop').classList.remove('over'); add(e.dataTransfer.files);};
function lock(value) {
  busy = value;
  document.querySelectorAll('button').forEach(b=>b.disabled=value);
  el('analyze').disabled = busy || !files.length;
  el('loading').hidden=!busy;
  el('sample').textContent = 'Örnek tepsiyle dene →';
  render();
  el('preview').querySelectorAll('button').forEach(b=>b.disabled=value);
}
async function analyze(sample) {
  if(busy) return;
  warn(); lock(true);
  el(sample?'sample':'analyze').textContent='Analiz ediliyor…';
  try {
    let selected=files;
    if(sample) {
      const res=await fetch('/example.jpg');
      if(!res.ok) throw Error();
      selected=[new File([await res.blob()],'tepsi.jpg',{type:'image/jpeg'})];
    }
    const body=new FormData();
    selected.forEach(f=>body.append('images',f));
    const response=await fetch('/analyze',{method:'POST',body});
    if(response.status===413) return warn('Fotoğrafların toplam boyutunu 16 MB altına indir.');
    if(!response.ok) throw Error();
    sessionStorage.setItem('analysisResults',JSON.stringify(await response.json()));
    location.assign('/results');
  } catch {warn('Analiz tamamlanamadı. Fotoğrafı ve bağlantını kontrol edip tekrar dene.');}
  finally {lock(false);}
}
el('sample').onclick=()=>analyze(true);
el('analyze').onclick=()=>analyze(false);
window.onpageshow=()=>lock(false);
