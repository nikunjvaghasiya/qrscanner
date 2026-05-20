document.addEventListener('DOMContentLoaded', () => {
    // -------------------------
    // Generate Form Logic
    // -------------------------
    const generateForm = document.getElementById('generate-form');
    if (generateForm) {
        generateForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            
            const bagName = document.getElementById('bag_name').value;
            
            const items = [];
            const rows = document.querySelectorAll('.item-row');
            rows.forEach(row => {
                const amount = row.querySelector('.item-amount').value;
                const quantity = row.querySelector('.item-quantity').value;
                if (amount && quantity) {
                    items.push({ amount, quantity });
                }
            });
            
            const submitBtn = document.getElementById('submit-btn');
            const btnText = submitBtn.querySelector('.btn-text');
            const loader = submitBtn.querySelector('.loader');
            const statusMsg = document.getElementById('status-message');
            
            // Loading state
            submitBtn.disabled = true;
            btnText.textContent = 'Generating...';
            loader.classList.remove('hidden');
            statusMsg.classList.add('hidden');
            
            try {
                const response = await fetch('/api/generate', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ bag_name: bagName, items: items })
                });
                
                if (response.ok) {
                    const data = await response.json();
                    
                    if(data.success) {
                        statusMsg.className = 'status-msg status-success mt-3';
                        statusMsg.innerHTML = `
                            ${data.message} 
                            <br><br>
                            <a href="${data.pdf_url}" target="_blank" class="btn btn-primary" style="text-decoration: none;">🖨️ Print QRs Now</a>
                        `;
                        statusMsg.classList.remove('hidden');
                        generateForm.reset();
                        
                        // Automatically open PDF in a new tab for printing
                        window.open(data.pdf_url, '_blank');
                    } else {
                        throw new Error(data.error || 'Failed to generate QR codes');
                    }
                } else {
                    const errorData = await response.json();
                    throw new Error(errorData.error || 'Failed to generate QR codes');
                }
            } catch (error) {
                statusMsg.className = 'status-msg status-error mt-3';
                statusMsg.textContent = error.message;
                statusMsg.classList.remove('hidden');
            } finally {
                submitBtn.disabled = false;
                btnText.textContent = 'Generate & Download PDF';
                loader.classList.add('hidden');
            }
        });
    }

    // -------------------------
    // Dispatch Form Logic
    // -------------------------
    const dispatchForm = document.getElementById('dispatch-form');
    if (dispatchForm) {
        dispatchForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            
            const bagId = document.getElementById('bag_id').value;
            const vendorId = document.getElementById('vendor_id').value;
            const statusMsg = document.getElementById('dispatch-status');
            const submitBtn = document.getElementById('dispatch-btn');
            
            submitBtn.disabled = true;
            statusMsg.classList.add('hidden');
            
            try {
                const response = await fetch('/api/dispatch', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ bag_id: bagId, vendor_id: vendorId })
                });
                
                const data = await response.json();
                
                if (response.ok && data.success) {
                    statusMsg.className = 'status-msg status-success mt-3';
                    statusMsg.textContent = data.message;
                    statusMsg.classList.remove('hidden');
                    dispatchForm.reset();
                } else {
                    throw new Error(data.error || 'Failed to dispatch bag');
                }
            } catch (error) {
                statusMsg.className = 'status-msg status-error mt-3';
                statusMsg.textContent = error.message;
                statusMsg.classList.remove('hidden');
            } finally {
                submitBtn.disabled = false;
            }
        });
    }

    // -------------------------
    // Scanner Logic
    // -------------------------
    const scannerInput = document.getElementById('scanner_input');
    const scanLogContainer = document.getElementById('scan-log-container');
    const scanStatusAlert = document.getElementById('scan-status-alert');
    
    if (scannerInput) {
        // Keeps focus on the input field when clicking anywhere on page
        document.addEventListener('click', (e) => {
            if(e.target.id !== 'returning_vendor') {
                scannerInput.focus();
            }
        });

        scannerInput.addEventListener('keypress', async (e) => {
            // Wait for "Enter" key which is sent by hardware scanners
            if (e.key === 'Enter') {
                e.preventDefault();
                const qrId = scannerInput.value.trim();
                const vendorId = document.getElementById('returning_vendor').value.trim();
                
                if (!qrId || !vendorId) {
                    alert("Please enter a returning vendor ID and scan a valid QR");
                    scannerInput.value = '';
                    return;
                }
                
                scannerInput.value = 'Processing...';
                scannerInput.disabled = true;
                
                try {
                    const response = await fetch('/api/scan', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ qr_id: qrId, vendor_id: vendorId })
                    });
                    
                    const data = await response.json();
                    
                    // Clear empty log text
                    const emptyLog = document.querySelector('.empty-log');
                    if (emptyLog) emptyLog.remove();
                    
                    // Create log entry
                    const logEntry = document.createElement('div');
                    logEntry.className = 'scan-log-item';
                    
                    const time = new Date().toLocaleTimeString();
                    
                    if (response.ok && data.success) {
                        // Success
                        scanStatusAlert.className = 'mt-3 scan-success';
                        scanStatusAlert.textContent = '✅ ' + data.message;
                        logEntry.classList.add('scan-success');
                        logEntry.innerHTML = `<div><strong>${data.qr_id}</strong><br><small class="text-secondary">${time}</small></div> <span class="badge" style="background:#10b981;color:white;">VERIFIED</span>`;
                    } else {
                        // Error/Flag
                        let alertClass = 'scan-error';
                        let badgeColor = '#ef4444'; // default red
                        let emoji = '❌';
                        
                        if (data.flag === 'wrong_vendor') {
                            alertClass = 'scan-warning';
                            badgeColor = '#f59e0b'; // orange for wrong vendor
                            emoji = '⚠️';
                        }
                        
                        scanStatusAlert.className = `mt-3 ${alertClass}`;
                        scanStatusAlert.textContent = `${emoji} FLAG (${data.flag}): ${data.message}`;
                        
                        logEntry.classList.add(alertClass);
                        logEntry.innerHTML = `<div><strong>${data.qr_id}</strong><br><small class="text-secondary">${data.message}</small></div> <span class="badge" style="background:${badgeColor};color:white;">${data.flag.toUpperCase()}</span>`;
                    }
                    
                    scanStatusAlert.classList.remove('hidden');
                    scanLogContainer.prepend(logEntry);
                    
                } catch (error) {
                    scanStatusAlert.className = 'mt-3 scan-error';
                    scanStatusAlert.textContent = '❌ Network Error: ' + error.message;
                    scanStatusAlert.classList.remove('hidden');
                } finally {
                    scannerInput.value = '';
                    scannerInput.disabled = false;
                    scannerInput.focus();
                }
            }
        });
        
        // Webcam Scanner Logic
        const btnHardware = document.getElementById('btn-hardware');
        const btnCamera = document.getElementById('btn-camera');
        const btnManual = document.getElementById('btn-manual');
        const hardwareArea = document.getElementById('hardware-scanner-area');
        const cameraArea = document.getElementById('camera-scanner-area');
        const manualArea = document.getElementById('manual-scanner-area');
        const manualInput = document.getElementById('manual_input');
        const btnManualSubmit = document.getElementById('btn-manual-submit');
        
        let html5QrcodeScanner = null;
        let isProcessingScan = false;

        async function processScan(qrId) {
            if(isProcessingScan) return;
            isProcessingScan = true;
            
            const vendorId = document.getElementById('returning_vendor').value.trim();
            if (!vendorId) {
                alert("Please enter a returning vendor ID");
                isProcessingScan = false;
                return;
            }
            
            try {
                const response = await fetch('/api/scan', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ qr_id: qrId, vendor_id: vendorId })
                });
                
                const data = await response.json();
                
                const emptyLog = document.querySelector('.empty-log');
                if (emptyLog) emptyLog.remove();
                
                const logEntry = document.createElement('div');
                logEntry.className = 'scan-log-item';
                const time = new Date().toLocaleTimeString();
                
                if (response.ok && data.success) {
                    scanStatusAlert.className = 'mt-3 scan-success';
                    scanStatusAlert.textContent = '✅ ' + data.message;
                    logEntry.classList.add('scan-success');
                    logEntry.innerHTML = `<div><strong>${data.qr_id}</strong><br><small class="text-secondary">${time}</small></div> <span class="badge" style="background:#10b981;color:white;">VERIFIED</span>`;
                } else {
                    let alertClass = 'scan-error';
                    let badgeColor = '#ef4444';
                    let emoji = '❌';
                    
                    if (data.flag === 'wrong_vendor') {
                        alertClass = 'scan-warning';
                        badgeColor = '#f59e0b';
                        emoji = '⚠️';
                    }
                    
                    scanStatusAlert.className = `mt-3 ${alertClass}`;
                    scanStatusAlert.textContent = `${emoji} FLAG (${data.flag}): ${data.message}`;
                    logEntry.classList.add(alertClass);
                    logEntry.innerHTML = `<div><strong>${data.qr_id}</strong><br><small class="text-secondary">${data.message}</small></div> <span class="badge" style="background:${badgeColor};color:white;">${data.flag.toUpperCase()}</span>`;
                }
                
                scanStatusAlert.classList.remove('hidden');
                scanLogContainer.prepend(logEntry);
                
            } catch (error) {
                scanStatusAlert.className = 'mt-3 scan-error';
                scanStatusAlert.textContent = '❌ Network Error: ' + error.message;
                scanStatusAlert.classList.remove('hidden');
            } finally {
                // Throttle the scans slightly so it doesn't read 10 times a second
                setTimeout(() => { isProcessingScan = false; }, 2000);
            }
        }

        btnHardware.addEventListener('click', () => {
            btnHardware.className = 'btn btn-primary';
            btnHardware.style.background = '';
            btnCamera.className = 'btn';
            btnCamera.style.background = 'rgba(255,255,255,0.1)';
            if(btnManual) {
                btnManual.className = 'btn';
                btnManual.style.background = 'rgba(255,255,255,0.1)';
            }
            
            hardwareArea.classList.remove('hidden');
            cameraArea.classList.add('hidden');
            if(manualArea) manualArea.classList.add('hidden');
            
            if(html5QrcodeScanner) {
                html5QrcodeScanner.clear();
                html5QrcodeScanner = null;
            }
            scannerInput.focus();
        });

        btnCamera.addEventListener('click', () => {
            btnCamera.className = 'btn btn-primary';
            btnCamera.style.background = '';
            btnHardware.className = 'btn';
            btnHardware.style.background = 'rgba(255,255,255,0.1)';
            if(btnManual) {
                btnManual.className = 'btn';
                btnManual.style.background = 'rgba(255,255,255,0.1)';
            }
            
            cameraArea.classList.remove('hidden');
            hardwareArea.classList.add('hidden');
            if(manualArea) manualArea.classList.add('hidden');
            
            if(!html5QrcodeScanner && typeof Html5QrcodeScanner !== 'undefined') {
                html5QrcodeScanner = new Html5QrcodeScanner(
                    "reader", { fps: 10, qrbox: 250 }, false);
                html5QrcodeScanner.render((decodedText, decodedResult) => {
                    processScan(decodedText.trim());
                }, (errorMessage) => {
                    // Ignore background scan errors
                });
            }
        });
        
        if (btnManual) {
            btnManual.addEventListener('click', () => {
                btnManual.className = 'btn btn-primary';
                btnManual.style.background = '';
                btnHardware.className = 'btn';
                btnHardware.style.background = 'rgba(255,255,255,0.1)';
                btnCamera.className = 'btn';
                btnCamera.style.background = 'rgba(255,255,255,0.1)';
                
                manualArea.classList.remove('hidden');
                hardwareArea.classList.add('hidden');
                cameraArea.classList.add('hidden');
                
                if(html5QrcodeScanner) {
                    html5QrcodeScanner.clear();
                    html5QrcodeScanner = null;
                }
                manualInput.focus();
            });
            
            const submitManualScan = () => {
                const qrId = manualInput.value.trim();
                if (qrId) {
                    processScan(qrId);
                    manualInput.value = '';
                    manualInput.focus();
                } else {
                    alert("Please enter a valid QR ID");
                }
            };
            
            btnManualSubmit.addEventListener('click', submitManualScan);
            
            manualInput.addEventListener('keypress', (e) => {
                if (e.key === 'Enter') {
                    e.preventDefault();
                    submitManualScan();
                }
            });
        }
    }
});
