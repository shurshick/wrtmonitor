document.addEventListener('DOMContentLoaded', () => {
    const selectAll = document.getElementById('select-all');
    const deviceSelects = document.querySelectorAll('.device-select');
    const batchActions = document.getElementById('batch-actions');
    const groupLinks = document.querySelectorAll('#group-list .list-group-item');
    const deviceRows = document.querySelectorAll('.device-row');
    
    // Checkbox logic
    function updateBatchActionsVisibility() {
        const checkedCount = document.querySelectorAll('.device-select:checked').length;
        batchActions.hidden = checkedCount === 0;
        selectAll.checked = checkedCount === deviceSelects.length && deviceSelects.length > 0;
    }

    selectAll?.addEventListener('change', (e) => {
        const isVisible = row => row.style.display !== 'none';
        deviceSelects.forEach(cb => {
            if (isVisible(cb.closest('tr'))) {
                cb.checked = e.target.checked;
            }
        });
        updateBatchActionsVisibility();
    });

    deviceSelects.forEach(cb => {
        cb.addEventListener('change', updateBatchActionsVisibility);
    });

    // Group filtering
    let currentGroupId = 'all';
    
    groupLinks.forEach(link => {
        link.addEventListener('click', (e) => {
            e.preventDefault();
            groupLinks.forEach(l => l.classList.remove('active'));
            link.classList.add('active');
            
            currentGroupId = link.dataset.groupId;
            
            deviceRows.forEach(row => {
                if (currentGroupId === 'all' || row.dataset.groupId === currentGroupId) {
                    row.style.display = '';
                } else {
                    row.style.display = 'none';
                    // uncheck if hidden
                    const cb = row.querySelector('.device-select');
                    if (cb.checked) {
                        cb.checked = false;
                    }
                }
            });
            updateBatchActionsVisibility();
        });
    });

    // Create Group
    document.getElementById('btn-create-group')?.addEventListener('click', () => {
        document.getElementById('createGroupModal').showModal();
    });
    document.querySelectorAll('#createGroupModal [data-bs-dismiss]').forEach(button => {
        button.onclick = () => document.getElementById('createGroupModal').close();
    });

    const token = document.querySelector('#create-group-form [name=csrf_token]').value;
    document.querySelectorAll('.batch-cmd').forEach(button => {
        button.onclick = async () => {
            const selected = [...deviceSelects].filter(box => box.checked);
            if (!selected.length || !confirm(button.textContent + '? Выбрано роутеров: ' + selected.length)) return;
            const errors = [];
            batchActions.querySelectorAll('button').forEach(b => b.disabled = true);
            for (const box of selected) {
                try {
                    const response = await fetch('/devices/' + box.value + '/web-command', {
                        method: 'POST',
                        headers: {Accept: 'application/json'},
                        body: new URLSearchParams({
                            csrf_token: token, command_type: button.dataset.cmd, confirmed: 'true'
                        })
                    });
                    const result = await response.json();
                    if (!response.ok || !result.command_id) throw new Error(result.detail || 'Команда не принята');
                    box.checked = false;
                } catch (error) {
                    errors.push(box.getAttribute('aria-label') + ': ' + error.message);
                }
            }
            batchActions.querySelectorAll('button').forEach(b => b.disabled = false);
            updateBatchActionsVisibility();
            alert(['В очереди: ' + (selected.length - errors.length), ...errors].join('\n'));
        };
    });
});
