const el=id=>document.getElementById(id);
const money=n=>n.toLocaleString('tr-TR',{minimumFractionDigits:2,maximumFractionDigits:2})+' TL';
function show(){
  const data=JSON.parse(sessionStorage.getItem('analysisResults')||'null');
  if(!data?.images?.length) return;
  const {images,foods,total,checkout_url}=data;
  el('results').hidden=false;
  el('summary').textContent=images.length+' fotoğrafta '+foods.length+' yemek tespit edildi.';
  const toggle=el('toggle');
  toggle.hidden=!foods.length;
  const photos=images.map((image,index)=>{
    const img=new Image();
    img.alt='Tepsi '+(index+1);
    img.src=image.annotated_image_url;
    el('photos').append(img);
    if(!image.detections.length){
      const p=document.createElement('p');
      p.textContent=image.error||'Bu fotoğrafta yemek tanınamadı.';
      el('photos').append(p);
    }
    return img;
  });
  toggle.onclick=()=>{
    const marked=toggle.getAttribute('aria-pressed')!=='true';
    toggle.setAttribute('aria-pressed',String(marked));
    toggle.textContent=marked?'Orijinali göster':'İşaretleri göster';
    photos.forEach((img,i)=>img.src=marked?images[i].annotated_image_url:images[i].image_url);
  };
  foods.forEach(food=>{
    const row=document.createElement('div'), label=document.createElement('div'), price=document.createElement('strong'), meta=document.createElement('small');
    row.className='line';
    label.textContent=food.display_name;
    meta.textContent='Model güveni %'+food.confidence.toLocaleString('tr-TR');
    label.append(meta); price.textContent=money(food.price);
    row.append(label,price); el('list').append(row);
  });
  el('total').textContent=money(total);
  if(/^\/payment\/[a-f0-9]{48}$/.test(checkout_url)){
    el('pay').href=checkout_url; el('pay').textContent='Ödemeye geç →';
  } else el('notice').textContent='Tüm tepsiler fiyatlandırılamadı. Daha net bir fotoğrafla tekrar dene.';
}
show();
