/** @odoo-module **/
/** A small 3D view: coloured steel, turned with one finger or the mouse. It has no dependency and knows nothing about the ERP. */

const VERTEX = `
attribute vec3 place; attribute vec3 normal; attribute vec4 colour; attribute vec3 number;
uniform mat4 view; uniform float picking; varying vec4 shade;
void main() {
    gl_Position = view * vec4(place, 1.0);
    if (colour.a < 0.5) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); }
    float light = 0.62 + 0.38 * abs(dot(normalize(normal), normalize(vec3(0.35, -0.55, 0.75))));
    shade = picking > 0.5 ? vec4(number, 1.0) : vec4(colour.rgb * light, 1.0);
}`;
const FRAGMENT = "precision mediump float; varying vec4 shade; void main() { gl_FragColor = shade; }";

export function multiply(a, b) {
    const out = new Float32Array(16);
    for (let c = 0; c < 4; c++) { for (let r = 0; r < 4; r++) {
        out[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3];
    } }
    return out;
}

/** Column-major matrix of a camera that looks at `aim` from `distance`, turned by `turn` and raised by `tilt`. The height is z. */
export function camera(aim, turn, tilt, distance, aspect) {
    const [ct, st, ci, si] = [Math.cos(turn), Math.sin(turn), Math.cos(tilt), Math.sin(tilt)];
    const back = [ci * st, -ci * ct, si], right = [ct, st, 0], up = [-si * st, si * ct, ci];
    const eye = aim.map((value, k) => value + back[k] * distance);
    const dot = (v) => v[0] * eye[0] + v[1] * eye[1] + v[2] * eye[2];
    const look = new Float32Array([right[0], up[0], back[0], 0, right[1], up[1], back[1], 0, right[2], up[2], back[2], 0, -dot(right), -dot(up), -dot(back), 1]);
    const near = distance / 100, far = distance * 20, f = 1 / Math.tan(0.4);
    const lens = new Float32Array([f / aspect, 0, 0, 0, 0, f, 0, 0, 0, 0, (far + near) / (near - far), -1, 0, 0, (2 * far * near) / (near - far), 0]);
    return { view: multiply(lens, look), right, up };
}

/** Flat triangles with their own corners, so that every face has one shade. `pieces`: [id, mark, points, corners]. */
export function build(pieces) {
    const count = pieces.reduce((sum, piece) => sum + piece[3].length, 0);
    const low = [Infinity, Infinity, Infinity], high = [-Infinity, -Infinity, -Infinity];
    for (const piece of pieces) { for (let i = 0; i < piece[2].length; i++) {
        const k = i % 3;
        if (piece[2][i] < low[k]) { low[k] = piece[2][i]; }
        if (piece[2][i] > high[k]) { high[k] = piece[2][i]; }
    } }
    const middle = count ? low.map((value, k) => (value + high[k]) / 2) : [0, 0, 0];
    const places = new Float32Array(count * 3), normals = new Int8Array(count * 4), numbers = new Uint8Array(count * 4), colours = new Uint8Array(count * 4);
    const ranges = [];
    let at = 0;
    pieces.forEach(([id, , points, corners], index) => {
        const start = at, number = index + 1;
        for (let t = 0; t < corners.length; t += 3) {
            const p = [0, 1, 2].map((c) => [0, 1, 2].map((k) => points[corners[t + c] * 3 + k] - middle[k]));
            const u = p[1].map((v, k) => v - p[0][k]), w = p[2].map((v, k) => v - p[0][k]);
            const n = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]];
            const long = Math.hypot(...n) || 1;
            for (let c = 0; c < 3; c++, at++) {
                places.set(p[c], at * 3);
                normals.set(n.map((v) => Math.round((v / long) * 127)), at * 4);
                numbers.set([number & 255, (number >> 8) & 255, (number >> 16) & 255], at * 4);
            }
        }
        ranges.push({ id, start, count: at - start });
    });
    const size = count ? Math.hypot(...high.map((value, k) => value - low[k])) : 1;
    return { places, normals, numbers, colours, ranges, count, size: size || 1 };
}

export class Viewer {
    constructor(canvas, onPick) {
        this.canvas = canvas;
        this.onPick = onPick;
        this.gl = canvas.getContext("webgl", { antialias: true });
        if (!this.gl) { throw new Error("webgl"); }
        this.program = this.link();
        this.pointers = new Map();
        this.scene = build([]);
        this.listen();
        this.fit();
        this.watcher = new ResizeObserver(() => this.draw());
        this.watcher.observe(canvas);
    }

    link() {
        const gl = this.gl, program = gl.createProgram();
        for (const [type, source] of [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, FRAGMENT]]) {
            const shader = gl.createShader(type);
            gl.shaderSource(shader, source);
            gl.compileShader(shader);
            gl.attachShader(program, shader);
        }
        ["place", "normal", "colour", "number"].forEach((name, index) => gl.bindAttribLocation(program, index, name));
        gl.linkProgram(program);
        if (!gl.getProgramParameter(program, gl.LINK_STATUS)) { throw new Error("webgl"); }
        return program;
    }

    load(pieces) {
        const gl = this.gl;
        this.scene = build(pieces);
        (this.buffers || []).forEach((buffer) => gl.deleteBuffer(buffer));
        const { places, normals, colours, numbers } = this.scene;
        this.buffers = [places, normals, colours, numbers].map((data) => {
            const buffer = gl.createBuffer();
            gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
            gl.bufferData(gl.ARRAY_BUFFER, data, data === colours ? gl.DYNAMIC_DRAW : gl.STATIC_DRAW);
            return buffer;
        });
        this.fit();
    }

    /** `colourOf(id)` gives [red, green, blue], or nothing to hide the piece. */
    paint(colourOf) {
        const { ranges, colours } = this.scene;
        for (const { id, start, count } of ranges) {
            const colour = colourOf(id);
            const value = colour ? [...colour, 255] : [0, 0, 0, 0];
            for (let i = start; i < start + count; i++) { colours.set(value, i * 4); }
        }
        if (this.buffers) {
            this.gl.bindBuffer(this.gl.ARRAY_BUFFER, this.buffers[2]);
            this.gl.bufferSubData(this.gl.ARRAY_BUFFER, 0, colours);
        }
        this.draw();
    }

    fit(tilt = 0.45, turn = -0.6) {
        Object.assign(this, { aim: [0, 0, 0], tilt, turn, distance: this.scene.size * 1.1 });
        this.draw();
    }

    render(picking) {
        const gl = this.gl, { canvas } = this;
        const ratio = Math.min(window.devicePixelRatio || 1, 2);
        const [wide, high] = [Math.max(1, Math.round(canvas.clientWidth * ratio)), Math.max(1, Math.round(canvas.clientHeight * ratio))];
        if (canvas.width !== wide || canvas.height !== high) { Object.assign(canvas, { width: wide, height: high }); }
        gl.viewport(0, 0, wide, high);
        gl.clearColor(...(picking ? [0, 0, 0, 1] : [0.957, 0.969, 0.965, 1]));
        gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
        if (!this.scene.count || !this.buffers) { return; }
        gl.enable(gl.DEPTH_TEST);
        gl.useProgram(this.program);
        this.lens = camera(this.aim, this.turn, this.tilt, this.distance, wide / high);
        gl.uniformMatrix4fv(gl.getUniformLocation(this.program, "view"), false, this.lens.view);
        gl.uniform1f(gl.getUniformLocation(this.program, "picking"), picking ? 1 : 0);
        [[3, gl.FLOAT, false], [3, gl.BYTE, true], [4, gl.UNSIGNED_BYTE, true], [3, gl.UNSIGNED_BYTE, true]].forEach(([size, type, normal], index) => {
            gl.bindBuffer(gl.ARRAY_BUFFER, this.buffers[index]);
            gl.enableVertexAttribArray(index);
            gl.vertexAttribPointer(index, size, type, normal, index ? 4 : 0, 0);
        });
        gl.drawArrays(gl.TRIANGLES, 0, this.scene.count);
    }

    draw() {
        if (this.frame) { return; }
        this.frame = requestAnimationFrame(() => { this.frame = 0; this.render(false); });
    }

    pick(x, y) {
        const gl = this.gl, box = this.canvas.getBoundingClientRect(), pixel = new Uint8Array(4);
        this.render(true);
        gl.readPixels(Math.round(((x - box.left) / box.width) * this.canvas.width), Math.round((1 - (y - box.top) / box.height) * this.canvas.height), 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, pixel);
        this.render(false);
        const found = this.scene.ranges[pixel[0] + pixel[1] * 256 + pixel[2] * 65536 - 1];
        this.onPick(found ? found.id : false);
    }

    move(dx, dy) {
        const step = (this.distance * 0.85) / (this.canvas.clientHeight || 1);
        const { right, up } = camera(this.aim, this.turn, this.tilt, this.distance, 1);
        this.aim = this.aim.map((value, k) => value - right[k] * dx * step + up[k] * dy * step);
        this.draw();
    }
    rotate(dx, dy) {
        this.turn -= dx * 0.008;
        this.tilt = Math.max(-1.55, Math.min(1.55, this.tilt + dy * 0.008));
        this.draw();
    }
    zoom(factor) {
        this.distance = Math.max(this.scene.size / 500, Math.min(this.scene.size * 6, this.distance * factor));
        this.draw();
    }

    listen() {
        const { canvas, pointers } = this;
        const spread = () => { const [a, b] = [...pointers.values()]; return Math.hypot(a.x - b.x, a.y - b.y) || 1; };
        this.events = {
            pointerdown: (ev) => {
                canvas.setPointerCapture(ev.pointerId);
                pointers.set(ev.pointerId, { x: ev.clientX, y: ev.clientY });
                this.still = pointers.size === 1 && ev.button === 0;
            },
            pointermove: (ev) => {
                const last = pointers.get(ev.pointerId);
                if (!last) { return; }
                const [dx, dy] = [ev.clientX - last.x, ev.clientY - last.y];
                if (Math.abs(dx) + Math.abs(dy) > 3) { this.still = false; } else if (this.still) { return; }
                const before = pointers.size === 2 ? spread() : 0;
                pointers.set(ev.pointerId, { x: ev.clientX, y: ev.clientY });
                if (pointers.size === 2) { this.zoom(before / spread()); this.move(dx / 2, dy / 2); }
                else if (ev.buttons & 2 || ev.shiftKey) { this.move(dx, dy); } else { this.rotate(dx, dy); }
            },
            pointerup: (ev) => {
                pointers.delete(ev.pointerId);
                if (this.still) { this.pick(ev.clientX, ev.clientY); }
                this.still = false;
            },
            pointercancel: (ev) => pointers.delete(ev.pointerId),
            wheel: (ev) => { ev.preventDefault(); this.zoom(Math.exp(Math.sign(ev.deltaY) * 0.12)); },
            contextmenu: (ev) => ev.preventDefault(),
            keydown: (ev) => {
                const step = { ArrowLeft: [-30, 0], ArrowRight: [30, 0], ArrowUp: [0, -30], ArrowDown: [0, 30] }[ev.key];
                if (step) { ev.shiftKey ? this.move(...step) : this.rotate(...step); } else if (["+", "="].includes(ev.key)) { this.zoom(0.85); } else if (ev.key === "-") { this.zoom(1.18); } else { return; }
                ev.preventDefault();
            },
        };
        for (const [name, handler] of Object.entries(this.events)) { canvas.addEventListener(name, handler, name === "wheel" ? { passive: false } : undefined); }
    }

    destroy() {
        for (const [name, handler] of Object.entries(this.events)) { this.canvas.removeEventListener(name, handler); }
        this.watcher.disconnect();
        cancelAnimationFrame(this.frame);
        this.gl.getExtension("WEBGL_lose_context")?.loseContext();
    }
}
