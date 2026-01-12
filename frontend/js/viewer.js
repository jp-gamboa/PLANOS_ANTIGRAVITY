/**
 * PLANOS_ANTIGRAVITY - SVG Viewer
 * Pan, zoom, and rendering for SVG canvas
 */

const Viewer = {
    svg: null,
    viewBox: { x: 0, y: 0, w: 1000, h: 800 },
    zoom: 1,
    pan: { x: 0, y: 0 },
    snapPoints: [],
    snapRadius: 10,

    init() {
        this.svg = document.getElementById('canvas-svg');
        this.setupMouseEvents();
    },

    setupMouseEvents() {
        const wrapper = document.getElementById('canvas-wrapper');
        let isPanning = false;
        let startPoint = { x: 0, y: 0 };

        wrapper.addEventListener('wheel', e => {
            e.preventDefault();
            const delta = e.deltaY > 0 ? 0.9 : 1.1;
            this.setZoom(this.zoom * delta, e.clientX, e.clientY);
        });

        wrapper.addEventListener('mousedown', e => {
            if (e.button === 1 || (e.button === 0 && e.ctrlKey)) {
                isPanning = true;
                startPoint = { x: e.clientX, y: e.clientY };
                wrapper.style.cursor = 'grabbing';
            }
        });

        wrapper.addEventListener('mousemove', e => {
            const coords = this.screenToWorld(e.clientX, e.clientY);
            document.getElementById('status-coords').textContent =
                `X: ${coords.x.toFixed(2)} Y: ${coords.y.toFixed(2)}`;

            if (isPanning) {
                const dx = (e.clientX - startPoint.x) / this.zoom;
                const dy = (e.clientY - startPoint.y) / this.zoom;
                this.pan.x -= dx;
                this.pan.y -= dy;
                startPoint = { x: e.clientX, y: e.clientY };
                this.updateViewBox();
            }

            // Snap indicator
            if (document.getElementById('snap-toggle').checked) {
                this.updateSnapIndicator(coords);
            }
        });

        wrapper.addEventListener('mouseup', () => {
            isPanning = false;
            wrapper.style.cursor = '';
        });

        wrapper.addEventListener('mouseleave', () => {
            isPanning = false;
            wrapper.style.cursor = '';
        });
    },

    setZoom(newZoom, cx, cy) {
        const oldZoom = this.zoom;
        this.zoom = Math.max(0.1, Math.min(20, newZoom));

        // Zoom toward cursor position
        if (cx !== undefined && cy !== undefined) {
            const rect = this.svg.getBoundingClientRect();
            const mx = (cx - rect.left) / rect.width;
            const my = (cy - rect.top) / rect.height;

            const scaleDiff = 1 - oldZoom / this.zoom;
            this.pan.x += this.viewBox.w * mx * scaleDiff;
            this.pan.y += this.viewBox.h * my * scaleDiff;
        }

        this.updateViewBox();
        document.getElementById('zoom-level').textContent = Math.round(this.zoom * 100) + '%';
    },

    updateViewBox() {
        const w = this.viewBox.w / this.zoom;
        const h = this.viewBox.h / this.zoom;
        const x = this.pan.x;
        const y = this.pan.y;
        this.svg.setAttribute('viewBox', `${x} ${y} ${w} ${h}`);
    },

    fitToView() {
        this.zoom = 1;
        this.pan = { x: 0, y: 0 };
        this.updateViewBox();
    },

    screenToWorld(screenX, screenY) {
        const rect = this.svg.getBoundingClientRect();
        const vb = this.svg.viewBox.baseVal;

        const x = vb.x + (screenX - rect.left) / rect.width * vb.width;
        const y = vb.y + (screenY - rect.top) / rect.height * vb.height;

        return { x, y };
    },

    setSnapPoints(vertices) {
        this.snapPoints = vertices || [];
        document.getElementById('status-snap').textContent =
            `Snap: ${this.snapPoints.length} puntos`;
    },

    findNearestSnap(worldX, worldY) {
        if (!this.snapPoints.length) return null;

        let nearest = null;
        let minDist = Infinity;

        for (const pt of this.snapPoints) {
            const dx = pt.x - worldX;
            const dy = pt.y - worldY;
            const dist = Math.sqrt(dx * dx + dy * dy);

            if (dist < minDist && dist < this.snapRadius / this.zoom) {
                minDist = dist;
                nearest = pt;
            }
        }

        return nearest;
    },

    updateSnapIndicator(worldCoords) {
        const snapLayer = document.getElementById('snap-layer');
        const nearest = this.findNearestSnap(worldCoords.x, worldCoords.y);

        snapLayer.innerHTML = '';

        if (nearest) {
            const size = 6 / this.zoom;
            snapLayer.innerHTML = `
                <rect x="${nearest.x - size / 2}" y="${nearest.y - size / 2}" 
                      width="${size}" height="${size}" 
                      fill="none" stroke="#3b82f6" stroke-width="${1 / this.zoom}" 
                      transform="rotate(45 ${nearest.x} ${nearest.y})"/>
            `;
        }
    },

    renderZones(zones) {
        const layer = document.getElementById('zones-layer');
        layer.innerHTML = '';

        for (const zone of zones) {
            if (!zone.points || zone.points.length < 3) continue;

            const points = zone.points.map(p => `${p[0]},${p[1]}`).join(' ');
            const isSelected = zone.id === window.AppState?.selectedZoneId;

            const color = this.getZoneColor(zone.type);
            const strokeWidth = isSelected ? 3 / this.zoom : 1.5 / this.zoom;

            layer.innerHTML += `
                <polygon points="${points}" 
                         fill="${color}" fill-opacity="0.2"
                         stroke="${isSelected ? '#3b82f6' : color}" 
                         stroke-width="${strokeWidth}"
                         data-zone-id="${zone.id}"
                         style="cursor: pointer;"/>
            `;

            // Centroid label
            const cx = zone.points.reduce((s, p) => s + p[0], 0) / zone.points.length;
            const cy = zone.points.reduce((s, p) => s + p[1], 0) / zone.points.length;
            const fontSize = 12 / this.zoom;

            layer.innerHTML += `
                <text x="${cx}" y="${cy}" 
                      font-size="${fontSize}" fill="#333" 
                      text-anchor="middle" dominant-baseline="middle">
                    ${zone.name}
                </text>
            `;
        }

        // Add click handlers
        layer.querySelectorAll('polygon').forEach(poly => {
            poly.addEventListener('click', e => {
                const zoneId = e.target.dataset.zoneId;
                if (zoneId && window.selectZone) window.selectZone(zoneId);
            });
        });
    },

    getZoneColor(type) {
        const colors = {
            kitchen: '#f59e0b',
            bathroom: '#06b6d4',
            bedroom: '#8b5cf6',
            living_room: '#22c55e',
            general: '#6b7280'
        };
        return colors[type] || colors.general;
    },

    highlightZone(zoneId) {
        this.renderZones(window.AppState?.zones || []);
    },

    renderPreview(previewData, targetSvg) {
        targetSvg = targetSvg || this.svg;

        // Render outlets
        let content = '';

        for (const outlet of previewData.outlets || []) {
            content += `<circle cx="${outlet.x}" cy="${outlet.y}" r="3" fill="#22c55e"/>`;
        }

        for (const light of previewData.lights || []) {
            content += `<circle cx="${light.x}" cy="${light.y}" r="4" fill="#f59e0b"/>`;
        }

        for (const sw of previewData.switches || []) {
            content += `<rect x="${sw.x - 2}" y="${sw.y - 2}" width="4" height="4" fill="#3b82f6"/>`;
        }

        if (previewData.panel_point) {
            const [px, py] = previewData.panel_point;
            content += `<rect x="${px - 5}" y="${py - 5}" width="10" height="10" fill="#ef4444"/>`;
        }

        targetSvg.innerHTML = content;
    }
};

// Initialize
document.addEventListener('DOMContentLoaded', () => Viewer.init());
window.Viewer = Viewer;
