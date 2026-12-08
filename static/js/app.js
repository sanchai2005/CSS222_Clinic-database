/**
 * Clinic Management System - Frontend Interactivity & AJAX Utilities
 */

// Modal Management
function openModal(id) {
    const modal = document.getElementById(id);
    if (modal) {
        modal.classList.remove('hidden');
        document.body.classList.add('overflow-hidden');
        if (id === 'quickAppModal') {
            syncWalkinNurseSelect();
            if (typeof loadWalkinAvailabilityPreview === 'function') {
                loadWalkinAvailabilityPreview();
            }
        }
        if (id === 'qrOnlineModal') {
            renderOnlineBookingQR();
        }
    }
}

function closeModal(id) {
    const modal = document.getElementById(id);
    if (modal) {
        modal.classList.add('hidden');
        document.body.classList.remove('overflow-hidden');
    }
}

// Toast Notification
function showToast(message, type = 'success') {
    const container = document.getElementById('toastContainer');
    if (!container) return;

    const toast = document.createElement('div');
    const isSuccess = type === 'success';
    const isError = type === 'error';

    toast.className = `transform transition-all duration-300 ease-out translate-y-2 opacity-0 flex items-center p-4 rounded-xl shadow-lg border text-sm max-w-sm pointer-events-auto ${
        isSuccess 
            ? 'bg-emerald-50 border-emerald-200 text-emerald-800' 
            : isError 
            ? 'bg-rose-50 border-rose-200 text-rose-800' 
            : 'bg-blue-50 border-blue-200 text-blue-800'
    }`;

    const icon = isSuccess 
        ? '<i class="fa-solid fa-circle-check text-emerald-500 mr-2.5 text-lg"></i>' 
        : isError 
        ? '<i class="fa-solid fa-circle-exclamation text-rose-500 mr-2.5 text-lg"></i>' 
        : '<i class="fa-solid fa-circle-info text-blue-500 mr-2.5 text-lg"></i>';

    toast.innerHTML = `${icon} <span class="font-medium">${message}</span>`;
    container.appendChild(toast);

    // Animate in
    requestAnimationFrame(() => {
        toast.classList.remove('translate-y-2', 'opacity-0');
    });

    // Auto remove
    setTimeout(() => {
        toast.classList.add('opacity-0', 'translate-y-2');
        setTimeout(() => toast.remove(), 300);
    }, 3500);
}

// Handle Generic Form Submission (JSON or FormData)
async function submitForm(form, url, method = 'POST') {
    const formData = new FormData(form);
    const data = Object.fromEntries(formData.entries());

    // Normalize optional foreign key fields: empty string -> null
    for (const key of ['nurse_id', 'appointment_id', 'patient_id', 'doctor_id']) {
        if (key in data && data[key] === '') {
            data[key] = null;
        }
    }

    try {
        const response = await fetch(url, {
            method: method,
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(data),
        });

        const result = await response.json();
        if (!response.ok) {
            throw new Error(result.detail || 'เกิดข้อผิดพลาดในการบันทึกข้อมูล');
        }
        return result;
    } catch (err) {
        showToast(err.message, 'error');
        throw err;
    }
}

// Live slot & conflict preview inside Walk-in Counter Modal
async function loadWalkinAvailabilityPreview() {
    const docSel = document.getElementById('walkinDoctorSelect');
    const dateInp = document.getElementById('walkinDateInput');
    const durSel = document.getElementById('walkinDurationSelect');
    const box = document.getElementById('walkinAvailabilityBox');
    if (!docSel || !dateInp || !durSel || !box) return;

    const docId = docSel.value;
    const dateVal = dateInp.value;
    const durVal = durSel.value || 30;
    if (!docId || !dateVal) {
        box.innerHTML = '<span class="text-slate-400">เลือกแพทย์และวันที่เพื่อดูคิวว่างและคิวที่มีอยู่</span>';
        return;
    }

    try {
        const res = await fetch(`/api/availability?doctor_id=${docId}&date=${encodeURIComponent(dateVal)}&duration=${durVal}`);
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || 'โหลดข้อมูลไม่สำเร็จ');

        let html = `<div class="font-medium text-slate-700 mb-1">ตารางแพทย์วัน${data.weekday_thai}: ${data.works_on_date ? `<span class="text-emerald-700">${data.shift_start} - ${data.shift_end} น.</span>` : '<span class="text-amber-600">ไม่ได้ออกตรวจตามตารางปกติ</span>'}</div>`;

        if (data.booked_ranges && data.booked_ranges.length > 0) {
            html += '<div class="text-[11px] text-rose-700 mb-1.5">คิวที่มีอยู่แล้ว (ห้ามทับซ้อน): ' +
                data.booked_ranges.map(b => `<span class="inline-block bg-rose-100 px-1.5 py-0.5 rounded mr-1 mb-0.5 font-mono">${b.start}-${b.end} (${b.channel === 'online' ? 'Online' : 'Walk-in'})</span>`).join('') +
                '</div>';
        } else {
            html += '<div class="text-[11px] text-emerald-700 mb-1.5">ยังไม่มีคิวในวันนี้ (ว่างตลอดช่วงเวลา)</div>';
        }

        const freeSlots = (data.slots || []).filter(s => s.available).slice(0, 8);
        if (freeSlots.length > 0) {
            html += '<div class="flex flex-wrap gap-1 items-center"><span class="text-[11px] text-slate-500 mr-1">แนะนำเวลาว่าง:</span>' +
                freeSlots.map(s => `<button type="button" onclick="document.getElementById('walkinTimeInput').value='${s.time}'" class="px-2 py-0.5 text-[11px] font-mono bg-white border border-clinic-300 text-clinic-700 hover:bg-clinic-600 hover:text-white rounded transition-colors">${s.time}</button>`).join('') +
                '</div>';
        }
        box.innerHTML = html;
    } catch (e) {
        box.innerHTML = `<span class="text-rose-500">${e.message}</span>`;
    }
}

// Quick / Normal Appointment Creation
async function handleCreateAppointment(event, modalId = 'quickAppModal') {
    event.preventDefault();
    const form = event.target;
    try {
        const res = await submitForm(form, '/api/appointments', 'POST');
        showToast('จองคิวนัดหมายสำเร็จเรียบร้อยแล้ว');
        closeModal(modalId);
        form.reset();
        setTimeout(() => window.location.reload(), 700);
    } catch (e) {
        console.error(e);
    }
}

// Update Appointment Status directly from table
async function updateAppointmentStatus(appId, newStatus) {
    try {
        const res = await fetch(`/api/appointments/${appId}/status`, {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ status: newStatus })
        });
        const data = await res.json();
        if (res.ok) {
            showToast(`อัปเดตสถานะคิว #${appId} เป็น "${newStatus}" เรียบร้อยแล้ว`);
            setTimeout(() => window.location.reload(), 600);
        } else {
            showToast(data.detail || 'ไม่สามารถอัปเดตสถานะได้', 'error');
        }
    } catch (e) {
        showToast('เกิดข้อผิดพลาดในการเชื่อมต่อเซิร์ฟเวอร์', 'error');
    }
}

// Generic Delete Entity
async function deleteEntity(endpoint, id, entityName = 'รายการ') {
    if (!confirm(`คุณแน่ใจหรือไม่ว่าต้องการลบ ${entityName} รหัส #${id} ? การกระทำนี้ไม่สามารถย้อนกลับได้`)) {
        return;
    }

    try {
        const res = await fetch(`${endpoint}/${id}`, { method: 'DELETE' });
        const data = await res.json();
        if (res.ok) {
            showToast(`ลบ ${entityName} เรียบร้อยแล้ว`);
            setTimeout(() => window.location.reload(), 600);
        } else {
            showToast(data.detail || `ไม่สามารถลบ ${entityName} ได้`, 'error');
        }
    } catch (e) {
        showToast('เกิดข้อผิดพลาดในการส่งคำขอลบ', 'error');
    }
}

// ====================================================================
// Active Nurse Counter Session (Shift Check-in stored in localStorage)
// ====================================================================
function getActiveNurseId() {
    return localStorage.getItem('clinicActiveNurseId') || '';
}

function setActiveNurseId(nurseId) {
    if (nurseId) {
        localStorage.setItem('clinicActiveNurseId', String(nurseId));
    } else {
        localStorage.removeItem('clinicActiveNurseId');
    }
    syncHeaderNurseSelector();
    syncWalkinNurseSelect();
}

function syncHeaderNurseSelector() {
    const headerSel = document.getElementById('headerActiveNurseSelect');
    if (!headerSel) return;
    let activeId = getActiveNurseId();
    // Auto-default to the first on-duty nurse if not set yet
    if (!activeId) {
        const onDutyOpt = headerSel.querySelector('option[data-onduty="true"]');
        if (onDutyOpt) {
            activeId = onDutyOpt.value;
            localStorage.setItem('clinicActiveNurseId', activeId);
        }
    }
    if (activeId) {
        headerSel.value = activeId;
    }
}

function syncWalkinNurseSelect() {
    const modalSel = document.getElementById('walkinNurseSelect');
    const hint = document.getElementById('walkinNurseHint');
    if (!modalSel) return;
    const activeId = getActiveNurseId();
    if (activeId) {
        modalSel.value = activeId;
    }
    if (hint) {
        const selectedOpt = modalSel.options[modalSel.selectedIndex];
        if (selectedOpt && selectedOpt.value) {
            const onDuty = selectedOpt.getAttribute('data-onduty') === 'true';
            hint.innerHTML = onDuty
                ? '<span class="text-emerald-700"><i class="fa-solid fa-circle-check mr-1"></i>อยู่ในช่วงเวลาเวรปกติ (ล็อกอัตโนมัติตามพยาบาลเข้าเวร)</span>'
                : '<span class="text-amber-600"><i class="fa-solid fa-triangle-exclamation mr-1"></i>อยู่นอกเวลาเวรปกติ (อนุญาตกรณีอยู่เวรแทน / OT)</span>';
        } else {
            hint.innerHTML = '';
        }
    }
}

document.addEventListener('DOMContentLoaded', () => {
    syncHeaderNurseSelector();
});

// ====================================================================
// Online Booking QR Code & Shareable Link Modal
// ====================================================================
function renderOnlineBookingQR() {
    const container = document.getElementById('onlineQrContainer');
    const urlInput = document.getElementById('onlineBookingUrlInput');
    const openLink = document.getElementById('onlineBookingDirectLink');
    if (!container) return;

    const fullUrl = `${window.location.origin}/online-booking`;
    if (urlInput) urlInput.value = fullUrl;
    if (openLink) openLink.href = fullUrl;

    container.innerHTML = '';
    if (typeof QRCode !== 'undefined') {
        new QRCode(container, {
            text: fullUrl,
            width: 196,
            height: 196,
            colorDark: '#0f766e',
            colorLight: '#ffffff',
            correctLevel: QRCode.CorrectLevel.M
        });
    } else {
        container.innerHTML = `<div class="p-4 text-xs text-slate-500">URL: ${fullUrl}</div>`;
    }
}

async function copyOnlineBookingUrl() {
    const urlInput = document.getElementById('onlineBookingUrlInput');
    if (!urlInput) return;
    try {
        await navigator.clipboard.writeText(urlInput.value);
        showToast('คัดลอกลิงก์หน้าจองออนไลน์เรียบร้อยแล้ว');
    } catch (e) {
        urlInput.select();
        document.execCommand('copy');
        showToast('คัดลอกลิงก์หน้าจองออนไลน์เรียบร้อยแล้ว');
    }
}
