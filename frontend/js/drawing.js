/**
 * PLANOS_ANTIGRAVITY - Drawing Tools
 * Polygon drawing with snap and ortho modes
 */

const Drawing = {
    isDrawing: false,
    drawingType: null,
    points: [],
    tempLine: null,

    startDrawing(type) {
        this.isDrawing = true;
        this.drawingType = type;
        this.points = [];
        this.setupDrawingEvents();
        document.getElementById('canvas-wrapper').style.cursor = 'crosshair';
    },

    setupDrawingEvents() {
        const wrapper = document.getElementById('canvas-wrapper');

        this.clickHandler = (e) => this.handleClick(e);
        this.moveHandler = (e) => this.handleMove(e);
        this.contextHandler = (e) => { e.preventDefault(); this.finishDrawing(); };

        wrapper.addEventListener('click', this.clickHandler);
        wrapper.addEventListener('mousemove', this.moveHandler);
        wrapper.addEventListener('contextmenu', this.contextHandler);
    },

    removeDrawingEvents() {
        const wrapper = document.getElementById('canvas-wrapper');
        wrapper.removeEventListener('click', this.clickHandler);
        wrapper.removeEventListener('mousemove', this.moveHandler);
        wrapper.removeEventListener('contextmenu', this.contextHandler);
    },

    handleClick(e) {
        if (!this.isDrawing) return;
        if (e.button !== 0) return;

        let coords = Viewer.screenToWorld(e.clientX, e.clientY);

        // Snap
        if (document.getElementById('snap-toggle').checked) {
            const snap = Viewer.findNearestSnap(coords.x, coords.y);
            if (snap) coords = snap;
        }

        // Ortho
        if (e.shiftKey && this.points.length > 0) {
            coords = this.applyOrtho(this.points[this.points.length - 1], coords);
        }

        this.points.push([coords.x, coords.y]);
        this.renderDrawing();
    },

    handleMove(e) {
        if (!this.isDrawing || this.points.length === 0) return;

        let coords = Viewer.screenToWorld(e.clientX, e.clientY);

        if (document.getElementById('snap-toggle').checked) {
            const snap = Viewer.findNearestSnap(coords.x, coords.y);
            if (snap) coords = snap;
        }

        if (e.shiftKey && this.points.length > 0) {
            coords = this.applyOrtho(this.points[this.points.length - 1], coords);
        }

        this.renderDrawing(coords);
    },

    applyOrtho(lastPoint, currentPoint) {
        const dx = Math.abs(currentPoint.x - lastPoint[0]);
        const dy = Math.abs(currentPoint.y - lastPoint[1]);

        if (dx > dy) {
            return { x: currentPoint.x, y: lastPoint[1] };
        } else {
            return { x: lastPoint[0], y: currentPoint.y };
        }
    },

    renderDrawing(mouseCoords = null) {
        const layer = document.getElementById('drawing-layer');
        layer.innerHTML = '';

        if (this.points.length === 0) return;

        const zoom = Viewer.zoom || 1;
        const strokeWidth = 2 / zoom;
        const pointSize = 4 / zoom;

        // Draw points
        for (const pt of this.points) {
            layer.innerHTML += `
                <circle cx="${pt[0]}" cy="${pt[1]}" r="${pointSize}" 
                        fill="#ef4444" stroke="white" stroke-width="${0.5 / zoom}"/>
            `;
        }

        // Draw lines
        if (this.points.length > 1) {
            const linePoints = this.points.map(p => `${p[0]},${p[1]}`).join(' ');
            layer.innerHTML += `
                <polyline points="${linePoints}" 
                          fill="none" stroke="#ef4444" stroke-width="${strokeWidth}"/>
            `;
        }

        // Temporary line to mouse
        if (mouseCoords && this.points.length > 0) {
            const lastPt = this.points[this.points.length - 1];
            layer.innerHTML += `
                <line x1="${lastPt[0]}" y1="${lastPt[1]}" 
                      x2="${mouseCoords.x}" y2="${mouseCoords.y}"
                      stroke="#ef4444" stroke-width="${strokeWidth}" stroke-dasharray="${5 / zoom}"/>
            `;

            // Closing line preview
            if (this.points.length >= 2) {
                layer.innerHTML += `
                    <line x1="${mouseCoords.x}" y1="${mouseCoords.y}" 
                          x2="${this.points[0][0]}" y2="${this.points[0][1]}"
                          stroke="#ef4444" stroke-width="${strokeWidth}" stroke-dasharray="${5 / zoom}" opacity="0.5"/>
                `;
            }
        }
    },

    finishDrawing() {
        if (!this.isDrawing) return;

        if (this.points.length >= 3) {
            // Close polygon
            if (this.drawingType === 'zone') {
                window.addZone(this.points);
            }
        }

        this.cancelDrawing();
    },

    cancelDrawing() {
        this.isDrawing = false;
        this.drawingType = null;
        this.points = [];

        document.getElementById('drawing-layer').innerHTML = '';
        document.getElementById('canvas-wrapper').style.cursor = '';

        this.removeDrawingEvents();
    }
};

window.Drawing = Drawing;
