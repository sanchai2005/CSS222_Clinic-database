/**
 * Clinic Management System - Frontend Interactivity & AJAX Utilities
 */

// Modal Management
function openModal(id) {
    const modal = document.getElementById(id);
    if (modal) {
        modal.querySelectorAll('select[data-searchable-select]').forEach(clearSelectSearch);
        modal.classList.remove('hidden');
        document.body.classList.add('overflow-hidden');
        if (id === 'quickAppModal') {
            syncWalkinNurseSelect(true);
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

function clearSelectSearch(select) {
    const wrapper = select.previousElementSibling;
    const search = wrapper && wrapper.querySelector('input[data-search-for-select="true"]');
    const results = wrapper && wrapper.querySelector('[data-search-results-for-select="true"]');
    if (search) {
        search.value = '';
        search.dispatchEvent(new Event('input', { bubbles: true }));
    }
    if (results) results.classList.add('hidden');
}

function initializeSearchableSelects() {
    document.querySelectorAll('select[data-searchable-select]').forEach(select => {
        if (select.dataset.searchInitialized === 'true') return;

        const compact = select.dataset.searchCompact === 'true';
        const wrapper = document.createElement('div');
        wrapper.dataset.searchableSelectWrapper = 'true';
        wrapper.className = compact ? 'relative inline-block align-middle' : 'relative w-full';

        const search = document.createElement('input');
        search.type = 'search';
        search.autocomplete = 'off';
        search.placeholder = select.dataset.searchPlaceholder || 'พิมพ์เพื่อค้นหา...';
        search.setAttribute('aria-label', search.placeholder);
        search.dataset.searchForSelect = 'true';
        search.setAttribute('aria-haspopup', 'listbox');
        search.setAttribute('aria-expanded', 'false');
        search.className = compact
            ? 'w-24 rounded border border-slate-200 bg-white px-1.5 py-1 text-[10px] focus:outline-none focus:ring-1 focus:ring-clinic-500'
            : 'mb-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-clinic-500';

        const options = Array.from(select.options);
        const results = document.createElement('div');
        results.dataset.searchResultsForSelect = 'true';
        results.setAttribute('role', 'listbox');
        results.className = 'hidden absolute left-0 top-full z-50 mt-1 max-h-56 w-full min-w-64 overflow-y-auto rounded-lg border border-slate-200 bg-white shadow-lg';

        const hideResults = () => {
            results.classList.add('hidden');
            search.setAttribute('aria-expanded', 'false');
        };

        const chooseOption = option => {
            select.value = option.value;
            search.value = '';
            hideResults();
            select.dispatchEvent(new Event('change', { bubbles: true }));
        };

        const renderSuggestions = () => {
            const term = search.value.trim().toLocaleLowerCase();
            results.replaceChildren();
            if (!term) {
                hideResults();
                return;
            }

            const digitTerm = term.replace(/\D/g, '');
            const isHnQuery = /^hn[-#\s]*/i.test(term);
            const matches = options.filter(option => {
                const searchText = `${option.textContent} ${option.dataset.searchText || ''}`.toLocaleLowerCase();
                const phoneDigits = (option.dataset.searchText || '').replace(/\D/g, '');
                return searchText.includes(term) ||
                    (!isHnQuery && digitTerm && phoneDigits.includes(digitTerm));
            }).slice(0, 10);

            if (matches.length === 0) {
                const empty = document.createElement('div');
                empty.className = 'px-3 py-2 text-sm text-slate-400';
                empty.textContent = 'ไม่พบรายการที่ตรงกัน';
                results.appendChild(empty);
            } else {
                matches.forEach(option => {
                    const suggestion = document.createElement('button');
                    suggestion.type = 'button';
                    suggestion.setAttribute('role', 'option');
                    suggestion.className = 'block w-full px-3 py-2 text-left text-sm hover:bg-clinic-50';
                    suggestion.textContent = option.textContent.trim();
                    suggestion.addEventListener('mousedown', event => event.preventDefault());
                    suggestion.addEventListener('click', () => chooseOption(option));
                    suggestion.addEventListener('keydown', event => {
                        if (event.key === 'ArrowDown') {
                            event.preventDefault();
                            const next = suggestion.nextElementSibling;
                            if (next && next.matches('button')) next.focus();
                        } else if (event.key === 'ArrowUp') {
                            event.preventDefault();
                            const previous = suggestion.previousElementSibling;
                            if (previous && previous.matches('button')) {
                                previous.focus();
                            } else {
                                search.focus();
                            }
                        } else if (event.key === 'Escape') {
                            hideResults();
                            search.focus();
                        }
                    });
                    results.appendChild(suggestion);
                });
            }
            results.classList.remove('hidden');
            search.setAttribute('aria-expanded', 'true');
        };

        wrapper.appendChild(search);
        wrapper.appendChild(results);
        select.parentNode.insertBefore(wrapper, select);
        select.dataset.searchInitialized = 'true';
        search.addEventListener('focus', () => search.select());
        search.addEventListener('input', renderSuggestions);
        search.addEventListener('keydown', event => {
            if (event.key === 'Escape') {
                hideResults();
            } else if (event.key === 'ArrowDown' && !results.classList.contains('hidden')) {
                const first = results.querySelector('button');
                if (first) {
                    event.preventDefault();
                    first.focus();
                }
            } else if (event.key === 'Enter' && !results.classList.contains('hidden')) {
                const first = results.querySelector('button');
                if (first) {
                    event.preventDefault();
                    first.click();
                }
            }
        });
        search.addEventListener('blur', () => setTimeout(hideResults, 150));
        select.addEventListener('change', () => {
            search.value = '';
            hideResults();
        });
        if (select.form) {
            select.form.addEventListener('reset', () => {
                setTimeout(() => {
                    search.value = '';
                    hideResults();
                }, 0);
            });
        }
    });

    if (!document.documentElement.dataset.searchableSelectOutsideClick) {
        document.addEventListener('pointerdown', event => {
            document.querySelectorAll('[data-searchable-select-wrapper="true"]').forEach(wrapper => {
                if (!wrapper.contains(event.target)) {
                    const results = wrapper.querySelector('[data-search-results-for-select="true"]');
                    if (results) results.classList.add('hidden');
                    const search = wrapper.querySelector('input[data-search-for-select="true"]');
                    if (search) search.setAttribute('aria-expanded', 'false');
                }
            });
        });
        document.documentElement.dataset.searchableSelectOutsideClick = 'true';
    }
}

let cachedPatientSearchData;
function getPatientSearchData() {
    if (!cachedPatientSearchData) {
        const data = document.getElementById('walkinPatientData');
        cachedPatientSearchData = data ? JSON.parse(data.textContent) : [];
    }
    return cachedPatientSearchData;
}

function getMatchingPatients(query) {
    const term = query.trim().toLocaleLowerCase();
    if (!term) return [];

    const hnTerm = term.replace(/^hn[-#\s]*/, '');
    const normalizedId = /^\d+$/.test(hnTerm) ? String(parseInt(hnTerm, 10)) : '';
    const digitsTerm = term.replace(/\D/g, '');
    const isHnQuery = /^hn[-#\s]*/i.test(term);
    return getPatientSearchData().filter(patient => {
        const patientId = String(patient.Patient_id);
        const phoneText = `${patient.Patient_phones || ''} ${patient.Patient_phone || ''}`.toLocaleLowerCase();
        const phoneDigits = phoneText.replace(/\D/g, '');
        return patient.Patient_name.toLocaleLowerCase().includes(term) ||
            phoneText.includes(term) ||
            (!isHnQuery && digitsTerm && phoneDigits.includes(digitsTerm)) ||
            (hnTerm && patientId.includes(hnTerm)) ||
            (normalizedId && patientId === normalizedId);
    }).slice(0, 10);
}

function showPatientSearchSuggestions(query, inputId, resultsId, hideIfNoMatches = false) {
    const input = document.getElementById(inputId);
    const results = document.getElementById(resultsId);
    if (!input || !results) return;

    results.replaceChildren();
    if (!query.trim()) {
        results.classList.add('hidden');
        input.setAttribute('aria-expanded', 'false');
        return;
    }

    const matches = getMatchingPatients(query);
    if (matches.length === 0 && hideIfNoMatches) {
        results.classList.add('hidden');
        input.setAttribute('aria-expanded', 'false');
        return;
    }
    if (matches.length === 0) {
        const empty = document.createElement('div');
        empty.className = 'px-3 py-2 text-sm text-slate-400';
        empty.textContent = 'ไม่พบรายชื่อที่ตรงกัน';
        results.appendChild(empty);
    } else {
        matches.forEach(patient => {
            const option = document.createElement('button');
            option.type = 'button';
            option.setAttribute('role', 'option');
            option.className = 'block w-full px-3 py-2 text-left text-sm hover:bg-clinic-50';
            option.textContent = `HN-${String(patient.Patient_id).padStart(4, '0')} - ${patient.Patient_name} (โทร ${patient.Patient_phone || 'ไม่มี'})`;
            option.addEventListener('mousedown', event => event.preventDefault());
            option.addEventListener('click', () => {
                input.value = `HN-${String(patient.Patient_id).padStart(4, '0')}`;
                results.classList.add('hidden');
                input.setAttribute('aria-expanded', 'false');
                if (input.form) input.form.requestSubmit();
            });
            results.appendChild(option);
        });
    }

    results.classList.remove('hidden');
    input.setAttribute('aria-expanded', 'true');
}

function handlePatientSearchSuggestionKeydown(event, resultsId) {
    const results = document.getElementById(resultsId);
    if (!results) return;

    if (event.key === 'Escape') {
        results.classList.add('hidden');
        event.currentTarget.setAttribute('aria-expanded', 'false');
    } else if (event.key === 'ArrowDown' && !results.classList.contains('hidden')) {
        const first = results.querySelector('button');
        if (first) {
            event.preventDefault();
            first.focus();
        }
    } else if (event.key === 'Enter' && !results.classList.contains('hidden')) {
        const first = results.querySelector('button');
        if (first) {
            event.preventDefault();
            first.click();
        }
    }
}

function hidePatientSearchSuggestions(resultsId) {
    const results = document.getElementById(resultsId);
    if (results) {
        const input = results.parentElement.querySelector('input[aria-haspopup="listbox"]');
        setTimeout(() => {
            results.classList.add('hidden');
            if (input) input.setAttribute('aria-expanded', 'false');
        }, 150);
    }
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initializeSearchableSelects);
} else {
    initializeSearchableSelects();
}

function searchWalkinPatients(query) {
    const results = document.getElementById('walkinPatientResults');
    const patientId = document.getElementById('walkinPatientId');
    if (!results || !patientId) return;

    patientId.value = '';
    results.replaceChildren();
    if (!query.trim()) {
        results.classList.add('hidden');
        return;
    }

    const matches = getMatchingPatients(query);

    if (matches.length === 0) {
        const empty = document.createElement('div');
        empty.className = 'px-3 py-2 text-sm text-slate-400';
        empty.textContent = 'ไม่พบคนไข้';
        results.appendChild(empty);
    } else {
        matches.forEach(patient => {
            const option = document.createElement('button');
            option.type = 'button';
            option.className = 'block w-full px-3 py-2 text-left text-sm hover:bg-clinic-50';
            option.textContent = `HN-${String(patient.Patient_id).padStart(4, '0')} - ${patient.Patient_name} (โทร ${patient.Patient_phone || 'ไม่มี'})`;
            option.addEventListener('click', () => {
                document.getElementById('walkinPatientSearch').value = option.textContent;
                patientId.value = patient.Patient_id;
                results.classList.add('hidden');
            });
            results.appendChild(option);
        });
    }
    results.classList.remove('hidden');
}

function searchAppointmentPatients(query) {
    const input = document.getElementById('appointmentPatientSearch');
    const patientId = document.getElementById('appointmentPatientId');
    const results = document.getElementById('appointmentPatientSuggestions');
    if (!input || !patientId || !results) return;

    patientId.value = '';
    patientId.removeAttribute('name');
    results.replaceChildren();
    if (!query.trim()) {
        results.classList.add('hidden');
        return;
    }

    const matches = getMatchingPatients(query);

    if (matches.length === 0) {
        const empty = document.createElement('div');
        empty.className = 'px-3 py-2 text-sm text-slate-400';
        empty.textContent = 'ไม่พบชื่อคนไข้';
        results.appendChild(empty);
    } else {
        matches.forEach(patient => {
            const option = document.createElement('button');
            option.type = 'button';
            option.setAttribute('role', 'option');
            option.className = 'block w-full px-3 py-2 text-left text-sm hover:bg-clinic-50';
            option.textContent = `HN-${String(patient.Patient_id).padStart(4, '0')} - ${patient.Patient_name} (โทร ${patient.Patient_phone || 'ไม่มี'})`;
            option.addEventListener('click', () => {
                input.value = patient.Patient_name;
                patientId.value = patient.Patient_id;
                patientId.name = 'patient_id';
                results.classList.add('hidden');
                input.form.requestSubmit();
            });
            results.appendChild(option);
        });
    }
    results.classList.remove('hidden');
}

function handleAppointmentPatientSearchKeydown(event) {
    const results = document.getElementById('appointmentPatientSuggestions');
    if (event.key === 'Escape' && results) {
        results.classList.add('hidden');
    } else if (event.key === 'ArrowDown' && results && !results.classList.contains('hidden')) {
        const firstResult = results.querySelector('button');
        if (firstResult) {
            event.preventDefault();
            firstResult.focus();
        }
    }
}

function hideAppointmentPatientSuggestions() {
    const results = document.getElementById('appointmentPatientSuggestions');
    if (results) {
        setTimeout(() => results.classList.add('hidden'), 150);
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
    if (modalId === 'quickAppModal' && !document.getElementById('walkinPatientId').value) {
        showToast('กรุณาค้นหาและเลือกคนไข้จากรายการ', 'error');
        return;
    }
    try {
        const res = await submitForm(form, '/api/appointments', 'POST');
        showToast('จองคิวนัดหมายสำเร็จเรียบร้อยแล้ว');
        closeModal(modalId);
        form.reset();
        const patientSearch = document.getElementById('walkinPatientSearch');
        const patientResults = document.getElementById('walkinPatientResults');
        if (patientSearch) patientSearch.value = '';
        if (patientResults) patientResults.classList.add('hidden');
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
    syncWalkinNurseSelect(true);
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

function syncWalkinNurseSelect(selectActiveNurse = false) {
    const modalSel = document.getElementById('walkinNurseSelect');
    const hint = document.getElementById('walkinNurseHint');
    if (!modalSel) return;
    const activeId = getActiveNurseId();
    if (selectActiveNurse && activeId) {
        modalSel.value = activeId;
    }
    if (hint) {
        const selectedOpt = modalSel.options[modalSel.selectedIndex];
        if (selectedOpt && selectedOpt.value) {
            const onDuty = selectedOpt.getAttribute('data-onduty') === 'true';
            hint.innerHTML = onDuty
                ? '<span class="text-emerald-700"><i class="fa-solid fa-circle-check mr-1"></i>อยู่ในช่วงเวลาเวรปกติ</span>'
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
