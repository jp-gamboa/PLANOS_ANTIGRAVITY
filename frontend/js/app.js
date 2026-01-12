/**
 * PLANOS_ANTIGRAVITY - Main Application
 * Entry point and API communication
 */

const API_BASE = '';

// State global
const AppState = {
    currentProject: null,
    currentFileId: null,
    selectedTool: 'select',
    selectedZoneId: null,
    zones: [],
    outlets: [],
    lights: [],
    panelPoint: null,
    config: null,
    zoom: 1,
    pan: { x: 0, y: 0 }
};

// Initialize app
document.addEventListener('DOMContentLoaded', async () => {
    await loadConfig();
    setupEventListeners();
    updateUI();
});

// API Functions
async function apiRequest(endpoint, options = {}) {
    try {
        const response = await fetch(`${API_BASE}${endpoint}`, {
            headers: { 'Content-Type': 'application/json', ...options.headers },
            ...options
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        return await response.json();
    } catch (error) {
        console.error('API Error:', error);
        throw error;
    }
}

async function loadConfig() {
    try {
        AppState.config = await apiRequest('/api/config');
        populateLightingList();
    } catch (e) {
        console.warn('Could not load config:', e);
    }
}

async function uploadDXF(file) {
    const formData = new FormData();
    formData.append('file', file);

    const response = await fetch('/api/dxf/upload', {
        method: 'POST',
        body: formData
    });

    if (!response.ok) throw new Error('Upload failed');
    return await response.json();
}

async function loadBlocks() {
    return await apiRequest('/api/blocks');
}

async function createProject(data) {
    return await apiRequest('/api/projects', {
        method: 'POST',
        body: JSON.stringify(data)
    });
}

async function saveProject() {
    if (!AppState.currentProject) return;

    const projectData = {
        panel_point: AppState.panelPoint,
        rooms: AppState.zones.map(z => ({
            id: z.id,
            name: z.name,
            room_type: z.type,
            polygon: z.points,
            wall_types: z.wallTypes || z.points.map(() => 'wall'),
            num_lights: z.numLights || 1,
            lighting_type_id: z.lightingType || 'bala_10w',
            switch_point: z.switchPoint,
            sub_zones: z.subZones || []
        }))
    };

    await apiRequest(`/api/projects/${AppState.currentProject.id}`, {
        method: 'PUT',
        body: JSON.stringify(projectData)
    });

    showNotification('Proyecto guardado');
}

async function generatePreview() {
    if (!AppState.currentProject) {
        showNotification('Primero guarda el proyecto', 'warning');
        return;
    }

    await saveProject();
    const preview = await apiRequest(`/api/projects/${AppState.currentProject.id}/preview`, { method: 'POST' });
    showPreviewModal(preview);
}

async function generateOutput() {
    if (!AppState.currentProject) return;

    const result = await apiRequest(`/api/projects/${AppState.currentProject.id}/generate`, { method: 'POST' });
    showNotification(`Generado: ${result.circuits_summary.power_circuits} circuitos potencia, ${result.circuits_summary.lighting_circuits} circuitos iluminación`);

    // Offer download
    downloadFile(`/api/projects/${AppState.currentProject.id}/download/circuits_json`, 'circuits.json');
}

// Event Listeners
function setupEventListeners() {
    // DXF Upload
    const uploadZone = document.getElementById('dxf-upload-zone');
    const fileInput = document.getElementById('dxf-file-input');

    uploadZone.addEventListener('click', () => fileInput.click());
    uploadZone.addEventListener('dragover', e => { e.preventDefault(); uploadZone.classList.add('dragover'); });
    uploadZone.addEventListener('dragleave', () => uploadZone.classList.remove('dragover'));
    uploadZone.addEventListener('drop', async e => {
        e.preventDefault();
        uploadZone.classList.remove('dragover');
        const file = e.dataTransfer.files[0];
        if (file) await handleFileUpload(file);
    });
    fileInput.addEventListener('change', async e => {
        if (e.target.files[0]) await handleFileUpload(e.target.files[0]);
    });

    // Tool buttons
    document.querySelectorAll('.tool-btn').forEach(btn => {
        btn.addEventListener('click', () => selectTool(btn.dataset.tool));
    });

    // Zoom controls
    document.getElementById('btn-zoom-in').addEventListener('click', () => setZoom(AppState.zoom * 1.2));
    document.getElementById('btn-zoom-out').addEventListener('click', () => setZoom(AppState.zoom / 1.2));
    document.getElementById('btn-zoom-fit').addEventListener('click', fitToView);

    // Header buttons
    document.getElementById('btn-new-project').addEventListener('click', newProject);
    document.getElementById('btn-save-project').addEventListener('click', saveProject);
    document.getElementById('btn-preview').addEventListener('click', generatePreview);
    document.getElementById('btn-generate').addEventListener('click', generateOutput);

    // Zone properties
    document.getElementById('lights-minus').addEventListener('click', () => adjustLights(-1));
    document.getElementById('lights-plus').addEventListener('click', () => adjustLights(1));
    document.getElementById('btn-apply-zone').addEventListener('click', applyZoneProperties);
    document.getElementById('btn-delete-zone').addEventListener('click', deleteSelectedZone);

    // Modal close buttons
    document.getElementById('close-preview').addEventListener('click', () => closeModal('preview-modal'));
    document.getElementById('btn-close-preview').addEventListener('click', () => closeModal('preview-modal'));
    document.getElementById('btn-confirm-generate').addEventListener('click', () => { closeModal('preview-modal'); generateOutput(); });

    // Block management
    document.getElementById('btn-manage-blocks').addEventListener('click', () => openModal('blocks-modal'));
    document.getElementById('close-blocks').addEventListener('click', () => closeModal('blocks-modal'));

    // Keyboard shortcuts
    document.addEventListener('keydown', handleKeyboard);
}

async function handleFileUpload(file) {
    showNotification('Cargando archivo...');

    try {
        const result = await uploadDXF(file);
        AppState.currentFileId = result.file_id;

        // Create project
        AppState.currentProject = await createProject({
            name: file.name.replace('.dxf', ''),
            dxf_file_id: result.file_id,
            dxf_filename: file.name
        });

        // Load SVG
        await loadSVGContent(result.file_id);

        // Update UI
        document.getElementById('loaded-file-name').textContent = file.name;
        document.getElementById('file-info').style.display = 'flex';
        document.getElementById('dxf-upload-zone').style.display = 'none';
        document.getElementById('canvas-placeholder').style.display = 'none';
        document.getElementById('canvas-svg').classList.add('active');

        // Load geometry for snap
        const geometry = await apiRequest(`/api/dxf/${result.file_id}/geometry`);
        Viewer.setSnapPoints(geometry.vertices);

        showNotification('Archivo cargado correctamente');
    } catch (error) {
        showNotification('Error al cargar archivo', 'error');
    }
}

async function loadSVGContent(fileId) {
    const response = await fetch(`/api/dxf/${fileId}/svg`);
    const svgContent = await response.text();

    // Parse and inject SVG content
    const parser = new DOMParser();
    const svgDoc = parser.parseFromString(svgContent, 'image/svg+xml');
    const svgElement = svgDoc.documentElement;

    // Get viewBox
    const viewBox = svgElement.getAttribute('viewBox');
    document.getElementById('canvas-svg').setAttribute('viewBox', viewBox);

    // Copy content to dxf-layer
    const dxfLayer = document.getElementById('dxf-layer');
    dxfLayer.innerHTML = '';

    Array.from(svgElement.children).forEach(child => {
        const clone = child.cloneNode(true);
        clone.style.opacity = '0.4';
        dxfLayer.appendChild(clone);
    });
}

// Tool Selection
function selectTool(tool) {
    AppState.selectedTool = tool;
    document.querySelectorAll('.tool-btn').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.tool === tool);
    });
    document.getElementById('status-mode').textContent = `Modo: ${getToolLabel(tool)}`;

    if (tool === 'draw-zone') {
        Drawing.startDrawing('zone');
    }
}

function getToolLabel(tool) {
    const labels = {
        'select': 'Selección',
        'draw-zone': 'Dibujar Zona',
        'add-outlet': 'Añadir Toma',
        'add-light': 'Añadir Luz',
        'add-switch': 'Interruptor',
        'add-panel': 'Tablero'
    };
    return labels[tool] || tool;
}

// Keyboard handling
function handleKeyboard(e) {
    if (e.target.tagName === 'INPUT' || e.target.tagName === 'SELECT') return;

    switch (e.key.toLowerCase()) {
        case 'z': selectTool('draw-zone'); break;
        case 'o': selectTool('add-outlet'); break;
        case 'l': selectTool('add-light'); break;
        case 's': if (e.ctrlKey) { e.preventDefault(); saveProject(); } break;
        case 'escape': Drawing.cancelDrawing(); selectTool('select'); break;
        case 'delete': deleteSelectedZone(); break;
    }
}

// Zone management
function addZone(points) {
    const zone = {
        id: 'zone_' + Date.now(),
        name: `Zona ${AppState.zones.length + 1}`,
        type: 'general',
        points: points,
        numLights: 1,
        lightingType: 'bala_10w',
        switchPoint: null,
        wallTypes: points.map(() => 'wall')
    };

    AppState.zones.push(zone);
    updateZonesList();
    updateStats();
    Viewer.renderZones(AppState.zones);

    selectZone(zone.id);
}

function selectZone(zoneId) {
    AppState.selectedZoneId = zoneId;
    const zone = AppState.zones.find(z => z.id === zoneId);

    if (zone) {
        document.getElementById('zone-properties').style.display = 'block';
        document.getElementById('zone-name').value = zone.name;
        document.getElementById('zone-type').value = zone.type;
        document.getElementById('zone-lights').value = zone.numLights;
    }

    updateZonesList();
    Viewer.highlightZone(zoneId);
}

function applyZoneProperties() {
    const zone = AppState.zones.find(z => z.id === AppState.selectedZoneId);
    if (!zone) return;

    zone.name = document.getElementById('zone-name').value;
    zone.type = document.getElementById('zone-type').value;
    zone.numLights = parseInt(document.getElementById('zone-lights').value);
    zone.lightingType = document.getElementById('zone-lighting-type').value;

    updateZonesList();
    Viewer.renderZones(AppState.zones);
    showNotification('Propiedades aplicadas');
}

function deleteSelectedZone() {
    if (!AppState.selectedZoneId) return;

    AppState.zones = AppState.zones.filter(z => z.id !== AppState.selectedZoneId);
    AppState.selectedZoneId = null;

    document.getElementById('zone-properties').style.display = 'none';
    updateZonesList();
    updateStats();
    Viewer.renderZones(AppState.zones);
}

function adjustLights(delta) {
    const input = document.getElementById('zone-lights');
    input.value = Math.max(0, Math.min(20, parseInt(input.value) + delta));
}

// UI Updates
function updateZonesList() {
    const container = document.getElementById('zones-list');

    if (AppState.zones.length === 0) {
        container.innerHTML = '<div class="empty-state"><span>No hay zonas definidas</span></div>';
        return;
    }

    container.innerHTML = AppState.zones.map(z => `
        <div class="zone-item ${z.id === AppState.selectedZoneId ? 'selected' : ''}" 
             onclick="selectZone('${z.id}')">
            <div class="zone-info">
                <span class="zone-name">${z.name}</span>
                <span class="zone-type">${z.type} • ${z.numLights} luces</span>
            </div>
        </div>
    `).join('');
}

function updateStats() {
    document.getElementById('stat-zones').textContent = AppState.zones.length;
    document.getElementById('stat-outlets').textContent = AppState.outlets.length;
    document.getElementById('stat-lights').textContent = AppState.lights.length;
}

function populateLightingList() {
    const container = document.getElementById('lighting-list');
    const select = document.getElementById('zone-lighting-type');

    const library = AppState.config?.lighting_library || [];

    container.innerHTML = library.map((item, i) => `
        <div class="lighting-item ${i === 0 ? 'selected' : ''}" data-id="${item.id}">
            <span class="lighting-icon">💡</span>
            <div class="lighting-info">
                <span class="lighting-name">${item.name}</span>
                <span class="lighting-watts">${item.watts}W</span>
            </div>
        </div>
    `).join('');

    select.innerHTML = library.map(item =>
        `<option value="${item.id}">${item.name} (${item.watts}W)</option>`
    ).join('');
}

// Zoom
function setZoom(newZoom) {
    AppState.zoom = Math.max(0.1, Math.min(10, newZoom));
    document.getElementById('zoom-level').textContent = Math.round(AppState.zoom * 100) + '%';
    Viewer.setZoom(AppState.zoom);
}

function fitToView() {
    AppState.zoom = 1;
    AppState.pan = { x: 0, y: 0 };
    document.getElementById('zoom-level').textContent = '100%';
    Viewer.fitToView();
}

// Modals
function openModal(id) { document.getElementById(id).classList.add('active'); }
function closeModal(id) { document.getElementById(id).classList.remove('active'); }

function showPreviewModal(previewData) {
    const statsContainer = document.getElementById('preview-stats');
    statsContainer.innerHTML = `
        <strong>Resumen:</strong> 
        ${previewData.outlets.length} tomas, 
        ${previewData.lights.length} luces, 
        ${previewData.circuits.length} circuitos
    `;

    Viewer.renderPreview(previewData, document.getElementById('preview-svg'));
    openModal('preview-modal');
}

// Notifications
function showNotification(message, type = 'success') {
    console.log(`[${type}] ${message}`);
    // TODO: Visual notification
}

// Utils
function downloadFile(url, filename) {
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
}

function newProject() {
    if (AppState.zones.length > 0) {
        if (!confirm('¿Crear nuevo proyecto? Se perderán los cambios no guardados.')) return;
    }

    AppState.zones = [];
    AppState.outlets = [];
    AppState.lights = [];
    AppState.panelPoint = null;
    AppState.currentProject = null;
    AppState.selectedZoneId = null;

    document.getElementById('file-info').style.display = 'none';
    document.getElementById('dxf-upload-zone').style.display = 'block';
    document.getElementById('canvas-placeholder').style.display = 'flex';
    document.getElementById('canvas-svg').classList.remove('active');
    document.getElementById('zone-properties').style.display = 'none';

    updateZonesList();
    updateStats();
}

// Expose functions globally
window.selectZone = selectZone;
window.AppState = AppState;
