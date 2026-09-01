const $ = (id) => document.getElementById(id);
let todayMedicines = [];
let reminderQueue = [];
let activeReminder = null;
const triggeredReminders = new Set();
let audioContext = null;
let alarmTimer = null;

function localDateString(d = new Date()) {
  const y = d.getFullYear(); const m = String(d.getMonth()+1).padStart(2,'0'); const day = String(d.getDate()).padStart(2,'0');
  return `${y}-${m}-${day}`;
}
function showToast(message){const t=$('toast');t.textContent=message;t.classList.add('show');clearTimeout(showToast.timer);showToast.timer=setTimeout(()=>t.classList.remove('show'),2800)}
function updateClock(){const now=new Date();$('currentDate').textContent=now.toLocaleDateString(undefined,{weekday:'long',year:'numeric',month:'long',day:'numeric'});$('currentTime').textContent=now.toLocaleTimeString(undefined,{hour:'2-digit',minute:'2-digit',second:'2-digit'});}

async function api(url, options={}){const response=await fetch(url,{headers:{'Content-Type':'application/json',...(options.headers||{})},...options});const data=await response.json().catch(()=>({}));if(!response.ok)throw new Error(data.error||'Request failed');return data;}

async function loadDashboard(){try{todayMedicines=await api('/api/medicines/today');renderToday();const all=await api('/api/medicines');renderUpcoming(all);checkReminders();}catch(e){showToast(e.message)}}
function renderToday(){const list=$('todayList');$('totalCount').textContent=todayMedicines.length;$('completedCount').textContent=todayMedicines.filter(m=>m.display_status==='Completed').length;$('pendingCount').textContent=todayMedicines.filter(m=>m.display_status!=='Completed').length;if(!todayMedicines.length){list.innerHTML='<div class="empty-state">No medicines are scheduled for today.</div>';return}list.innerHTML=todayMedicines.map(m=>medicineRow(m)).join('')}
function renderUpcoming(all){const today=localDateString();const upcoming=all.filter(m=>m.date>today).slice(0,8);const list=$('upcomingList');if(!upcoming.length){list.innerHTML='<div class="empty-state">No upcoming medicines found.</div>';return}list.innerHTML=upcoming.map(m=>medicineRow(m,true)).join('')}
function medicineRow(m, upcoming=false){const status=m.display_status||m.status||'Pending';return `<div class="medicine-row"><div class="med-time">${formatTime(m.time)}</div><div><div class="med-name">${escapeHtml(m.medicine_name)}</div><div class="med-meta">${escapeHtml(m.dosage)}${upcoming?' · '+formatDate(m.date):''}${m.frequency!=='Once'?' · '+m.frequency:''}</div></div><span class="badge ${status==='Completed'?'completed':'pending'}">● ${status}</span><div class="row-actions"><button class="icon-btn" onclick="editMedicine(${m.id})">Edit</button><button class="icon-btn" onclick="completeMedicine(${m.id})">Done</button><button class="icon-btn delete" onclick="deleteMedicine(${m.id})">Delete</button></div></div>`}
function formatTime(t){const [h,min]=t.split(':').map(Number);const d=new Date();d.setHours(h,min,0);return d.toLocaleTimeString(undefined,{hour:'2-digit',minute:'2-digit'})}
function formatDate(d){return new Date(d+'T00:00:00').toLocaleDateString(undefined,{day:'2-digit',month:'short',year:'numeric'})}
function escapeHtml(s=''){return s.replace(/[&<>'"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[c]))}

function openMedicineForm(m=null){$('medicineModal').classList.remove('hidden');$('medicineForm').reset();$('medicineId').value=m?.id||'';$('barcode').value=m?.barcode||'';$('medicineName').value=m?.medicine_name||'';$('dosage').value=m?.dosage||'';$('medicineDate').value=m?.date||localDateString();$('medicineTime').value=m?.time||'08:00';$('frequency').value=m?.frequency||'Once';$('notes').value=m?.notes||'';$('formTitle').textContent=m?'Edit Medicine':'Manual Medicine Entry';$('formEyebrow').textContent=m?'EDIT MEDICINE':'ADD MEDICINE';}
function closeMedicineForm(){$('medicineModal').classList.add('hidden')}
async function submitMedicine(e){e.preventDefault();const payload={barcode:$('barcode').value.trim(),medicine_name:$('medicineName').value.trim(),dosage:$('dosage').value.trim(),date:$('medicineDate').value,time:$('medicineTime').value,frequency:$('frequency').value,notes:$('notes').value.trim()};try{const id=$('medicineId').value;if(id)await api(`/api/medicines/${id}`,{method:'PUT',body:JSON.stringify(payload)});else await api('/api/medicines',{method:'POST',body:JSON.stringify(payload)});closeMedicineForm();showToast(id?'Medicine updated.':'Medicine saved successfully.');await loadDashboard()}catch(e){showToast(e.message)}}
async function editMedicine(id){const m=(await api('/api/medicines')).find(x=>x.id===id);if(m)openMedicineForm(m)}
async function deleteMedicine(id){if(!confirm('Are you sure you want to delete this medicine?'))return;try{await api(`/api/medicines/${id}`,{method:'DELETE'});showToast('Medicine deleted.');await loadDashboard()}catch(e){showToast(e.message)}}
async function completeMedicine(id){try{await api(`/api/medicines/${id}/complete`,{method:'POST'});showToast('Medicine marked as completed.');if(activeReminder?.id===id)closeReminder();await loadDashboard()}catch(e){showToast(e.message)}}

function openScanner(){ $('scannerModal').classList.remove('hidden'); $('scannerInput').value=''; $('scannerMessage').textContent='Ready to scan.'; setTimeout(()=>$('scannerInput').focus(),100); }
function closeScanner(){ $('scannerModal').classList.add('hidden'); }
async function lookupBarcode(){const code=$('scannerInput').value.trim();if(!code){$('scannerMessage').textContent='Please scan or enter a barcode.';return}try{const result=await api(`/api/medicines/barcode/${encodeURIComponent(code)}`);if(result.found){$('scannerMessage').textContent=`Found: ${result.medicine.medicine_name}. Opening details...`;closeScanner();openMedicineForm({...result.medicine});}else{$('scannerMessage').textContent=result.message;closeScanner();openMedicineForm({barcode:code,date:localDateString(),time:'08:00',frequency:'Once'});}}catch(e){$('scannerMessage').textContent=e.message}}

function checkReminders(){const now=new Date();const hhmm=`${String(now.getHours()).padStart(2,'0')}:${String(now.getMinutes()).padStart(2,'0')}`;const today=localDateString();for(const m of todayMedicines){if(m.display_status==='Completed')continue;const key=`${today}_${m.id}_${m.time}`;if(m.time===hhmm&&!triggeredReminders.has(key)){triggeredReminders.add(key);reminderQueue.push(m);if(!activeReminder)showNextReminder();}}}
function showNextReminder(){if(!reminderQueue.length){activeReminder=null;stopAlarm();return}activeReminder=reminderQueue.shift();$('reminderMedicine').textContent=activeReminder.medicine_name;$('reminderDosage').textContent=activeReminder.dosage;$('reminderTime').textContent=`Scheduled for ${formatTime(activeReminder.time)}`;$('reminderNotes').textContent=activeReminder.notes?`Note: ${activeReminder.notes}`:'';$('reminderModal').classList.remove('hidden');startAlarm();}
function closeReminder(){stopAlarm();$('reminderModal').classList.add('hidden');activeReminder=null;setTimeout(showNextReminder,100)}
function startAlarm(){stopAlarm();try{audioContext=audioContext||new (window.AudioContext||window.webkitAudioContext)();const beep=()=>{if(!audioContext)return;const osc=audioContext.createOscillator();const gain=audioContext.createGain();osc.frequency.value=880;osc.type='sine';gain.gain.setValueAtTime(.0001,audioContext.currentTime);gain.gain.exponentialRampToValueAtTime(.18,audioContext.currentTime+.02);gain.gain.exponentialRampToValueAtTime(.0001,audioContext.currentTime+.35);osc.connect(gain);gain.connect(audioContext.destination);osc.start();osc.stop(audioContext.currentTime+.38)};beep();alarmTimer=setInterval(beep,800);}catch(e){console.warn('Audio could not start:',e)}}
function stopAlarm(){if(alarmTimer){clearInterval(alarmTimer);alarmTimer=null}}

$('openManualBtn').onclick=()=>openMedicineForm();$('openScannerBtn').onclick=openScanner;$('closeMedicineModal').onclick=closeMedicineForm;$('cancelMedicineBtn').onclick=closeMedicineForm;$('closeScannerModal').onclick=closeScanner;$('closeScannerBtn').onclick=closeScanner;$('useBarcodeBtn').onclick=lookupBarcode;$('scannerInput').addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();lookupBarcode()}});$('medicineForm').addEventListener('submit',submitMedicine);$('refreshBtn').onclick=loadDashboard;$('dismissReminderBtn').onclick=closeReminder;$('completeReminderBtn').onclick=()=>activeReminder&&completeMedicine(activeReminder.id);
setInterval(updateClock,1000);setInterval(checkReminders,1000);setInterval(loadDashboard,30000);updateClock();loadDashboard();
