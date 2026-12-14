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
    remove.textContent = 'KaldÄ±r';
    remove.setAttribute('aria-label',file.name+' dosyasÄ±nÄ± kaldÄ±r');
    remove.onclick = () => { files.splice(i,1); warn(); render(); };
    row.append(image,name,remove);
    preview.append(row);
  });
  el('analyze').disabled = !files.length || busy;
  el('analyze').textContent = files.length ? files.length+' fotoÄŸrafÄ± analiz et â†’' : 'Analiz et â†’';
}
function add(list) {
  if (busy || !list.length) return;
  if(list.length>1) return warn('Tek seferde bir fotoğraf seç.');
  const next = [...list];
  if (next.some(f=>!(/\.(png|jpe?g)$/i.test(f.name)))) return warn('Sadece JPG ve PNG fotoÄŸraflarÄ± seÃ§ebilirsin.');
  if (next.reduce((n,f)=>n+f.size,0)>limit) return warn('Toplam boyut 16 MB sÄ±nÄ±rÄ±nÄ± aÅŸÄ±yor. Daha kÃ¼Ã§Ã¼k fotoÄŸraflar seÃ§.');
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
  el('sample').textContent = 'Ã–rnek tepsiyle dene â†’';
  render();
  el('preview').querySelectorAll('button').forEach(b=>b.disabled=value);
}
const menu = [
  ['Mercimek Çorbası',60],['Tarhana Çorbası',65],['Şehriye Çorbası',55],
  ['Bulgur Pilavı',70],['Makarna',75],['Et Sote',200],['Patlıcan Kebabı',170],
  ['Biber Dolması',130],['Salata',45],['Sütlaç',80]
];
let session;
function overlap(a,b){
  const w=Math.max(0,Math.min(a.x+a.w,b.x+b.w)-Math.max(a.x,b.x));
  const h=Math.max(0,Math.min(a.y+a.h,b.y+b.h)-Math.max(a.y,b.y));
  return w*h/(a.w*a.h+b.w*b.h-w*h);
}
function detect(data){
  const boxes=[], keep=[], n=8400;
  for(let i=0;i<n;i++){
    let score=0.18,id=-1;
    for(let j=0;j<menu.length;j++){
      const value=data[(j+4)*n+i];
      if(value>score){score=value; id=j;}
    }
    if(id<0) continue;
    const w=data[2*n+i],h=data[3*n+i];
    boxes.push({id,score,w,h,x:data[i]-w/2,y:data[n+i]-h/2});
  }
  for(const box of boxes.sort((a,b)=>b.score-a.score)){
    if(keep.every(b=>overlap(b,box)<0.45)) keep.push(box);
    if(keep.length===300) break;
  }
  return keep.sort((a,b)=>a.y-b.y);
}
async function analyze(sample){
  if(busy) return;
  warn();lock(true);
  el(sample?'sample':'analyze').textContent='Analiz ediliyor…';
  try {
    const img=new Image();
    img.src=sample?'tepsi.jpg':URL.createObjectURL(files[0]);
    await img.decode();
    const canvas=document.createElement('canvas'),ctx=canvas.getContext('2d');
    canvas.width=canvas.height=640;
    const scale=640/Math.max(img.naturalWidth,img.naturalHeight);
    const w=Math.round(img.naturalWidth*scale),h=Math.round(img.naturalHeight*scale);
    const x=Math.floor((640-w)/2),y=Math.floor((640-h)/2);
    ctx.fillStyle='#727272';ctx.fillRect(0,0,640,640);
    ctx.drawImage(img,x,y,w,h);
    const rgba=ctx.getImageData(0,0,640,640).data,n=640*640;
    const pixels=new Float32Array(3*n);
    for(let i=0;i<n;i++) for(let c=0;c<3;c++) pixels[c*n+i]=rgba[4*i+c]/255;
    ort.env.wasm.numThreads=1;
    session ??= await ort.InferenceSession.create('./yemek.onnx',{executionProviders:['wasm']});
    const output=await session.run({images:new ort.Tensor('float32',pixels,[1,3,640,640])});
    const boxes=detect(output.output.data);
    canvas.width=w*2;canvas.height=h*2;
    ctx.drawImage(img,0,0,w*2,h*2);
    ctx.scale(2,2);ctx.translate(-x,-y);ctx.font='bold 12px Arial';ctx.lineWidth=2;
    let total=0;
    for(const b of boxes){
      const [name,price]=menu[b.id];
      total+=price;
      ctx.fillStyle=ctx.strokeStyle='#00614e';
      ctx.strokeRect(b.x,b.y,b.w,b.h);
      const top=Math.max(y,b.y-18);
      ctx.fillRect(b.x,top,ctx.measureText(name).width+10,18);
      ctx.fillStyle='white';ctx.fillText(name,b.x+5,top+13);
      const row=document.createElement('div');row.className='line';
      row.innerHTML='<div>'+name+'<small>Model güveni %'+(b.score*100).toFixed(1).replace('.',',')+'</small></div><strong>'+price+',00 TL</strong>';
      el('list').append(row);
    }
    const marked=canvas.toDataURL('image/jpeg',0.94),original=img.src;
    img.src=marked;img.alt='Analiz edilen tepsi';el('photos').append(img);
    el('toggle').onclick=()=>{
      const active=img.src!==marked;
      img.src=active?marked:original;
      el('toggle').textContent=active?'Orijinali göster':'İşaretleri göster';
      el('toggle').setAttribute('aria-pressed',String(active));
    };
    el('summary').textContent=boxes.length+' yemek tespit edildi.';
    el('total').textContent=total+',00 TL';
    if(!boxes.length){
      el('notice').textContent='Yemek tanınamadı. Daha net bir fotoğraf seç.';
      el('toggle').hidden=true;
    }else{
      el('pay').textContent='Ödeme provasına geç →';
      el('pay').onclick=e=>{
        e.preventDefault();
        el('notice').textContent='Prova tamamlandı. Kart bilgisi alınmadı, para çekilmedi.';
        el('pay').textContent='Yeni analiz →';el('pay').onclick=null;
        const steps=el('resultPage').querySelectorAll('li');
        steps[1].removeAttribute('aria-current');steps[1].className='done';
        steps[2].setAttribute('aria-current','step');
        el('resultPage').querySelector('h1').textContent='Ödeme provası';
      };
    }
    document.querySelector('body>header').hidden=true;
    document.querySelector('body>main').hidden=true;
    el('resultPage').hidden=el('results').hidden=false;
    window.scrollTo(0,0);
  }catch(err){
    console.error(err);warn('Analiz tamamlanamadı. Fotoğrafı ve internet bağlantını kontrol edip tekrar dene.');
  }finally{lock(false);}
}
el('sample').onclick=()=>analyze(true);
el('analyze').onclick=()=>analyze(false);
