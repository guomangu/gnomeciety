import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {ExtensionState} from 'resource:///org/gnome/shell/misc/extensionUtils.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import GLib from 'gi://GLib';
import Clutter from 'gi://Clutter';
import {Activities} from './activities.js';

const home = GLib.get_home_dir();
const now = () => GLib.get_monotonic_time();

function check(ok, message) {
    if (!ok)
        throw Error(message);
}

export default class GridLab extends Extension {
    enable() {
        if (GLib.getenv('DD_GRID') !== home || !home.startsWith('/tmp/dd-grid.') ||
            GLib.getenv('WAYLAND_DISPLAY') !== 'wayland-ddgrid' ||
            GLib.getenv('GSETTINGS_BACKEND') !== 'keyfile')
            return;
        this.run().then(() => {
            console.log('GRID PASS');
            GLib.file_set_contents(home + '/result', 'PASS');
        }).catch(error => {
            console.error('GRID', error, error.stack);
            GLib.file_set_contents(home + '/result', 'FAIL');
        });
    }

    sleep(ms) {
        return new Promise(resolve => {
            this.timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, ms, () => {
                this.timer = 0;
                resolve();
                return GLib.SOURCE_REMOVE;
            });
        });
    }

    async move(x, y) {
        this.mouse.notify_absolute_motion(now(), x - 1, y - 1);
        await this.sleep(180);
        this.mouse.notify_absolute_motion(now(), x, y);
        await this.sleep(150);
        const [px, py] = global.get_pointer();
        check(Math.abs(px - x) <= 2 && Math.abs(py - y) <= 2, 'pointer missed target');
        return global.stage.get_actor_at_pos(Clutter.PickMode.REACTIVE, px, py);
    }

    async clickPage(display, page) {
        const grid = display._grid;
        const indicator = display._pageIndicators.get_child_at_index(page);
        check(indicator?.mapped && indicator.reactive, 'missing page indicator');
        const [x, y] = indicator.get_transformed_position();
        const [width, height] = indicator.get_transformed_size();
        const hit = await this.move(x + width / 2, y + height / 2);
        check(hit && (hit === indicator || indicator.contains(hit)), 'indicator obstructed');
        const vertical = grid.layout_manager.orientation === Clutter.Orientation.VERTICAL;
        const adjustment = vertical ? grid.vadjustment : grid.hadjustment;
        const before = adjustment.value;
        this.mouse.notify_button(now(), 1, Clutter.ButtonState.PRESSED);
        await this.sleep(120);
        this.mouse.notify_button(now(), 1, Clutter.ButtonState.RELEASED);
        await this.sleep(800);
        console.log('GRID page', page, grid.currentPage, before, adjustment.value, adjustment.page_size);
        check(Main.overview.visible && display.mapped && display.opacity > 0 &&
            !this.activities?.scroll.visible, 'application grid lost or covered');
        check(grid.currentPage === page, 'wrong selected page');
        check(adjustment.page_size > 0 && Math.abs(adjustment.value - before) > 1 &&
            Math.abs(adjustment.value - page * adjustment.page_size) <= 2, 'grid did not move');
    }

    async run() {
        await this.sleep(4500);
        Main.overview.hide();
        await this.sleep(700);
        check(Main.layoutManager.monitors.length === 2, 'expected two monitors');
        if (GLib.getenv('DD_VSHELL') === '1')
            check(Main.extensionManager.lookup('vertical-workspaces@G-dH.github.com')?.state ===
                ExtensionState.ACTIVE, 'V-Shell not active');
        const seat = global.stage.get_context().get_backend().get_default_seat();
        this.mouse = seat.create_virtual_device(Clutter.InputDeviceType.POINTER_DEVICE);
        if (GLib.getenv('DD_CARDS') === '1') {
            const data = {cards: Array.from({length: 15}, () => ['1', 'Test', true, 2])};
            const entry = {id: 'pc', name: 'PC', activate: true, data};
            this.activities = new Activities({
                auto: {entries: new Map([['pc', entry]])},
                refresh() {}, pollImports() {}, endPoll() {}, button: {menu: {isOpen: false}},
            }, text => text);
        }
        await this.move(340, 327);
        Main.overview.show();
        await this.sleep(900);
        const controls = Main.overview._overview.controls;
        check(Main.overview.visible && controls._stateAdjustment.value === 1 &&
            (!this.activities || this.activities.scroll.visible), 'window picker unavailable');
        Main.overview.hide();
        await this.sleep(700);
        Main.overview.showApps();
        await this.sleep(1700);
        const display = controls.appDisplay;
        check(Main.overview.visible && controls._stateAdjustment.value === 2 &&
            display.mapped && display.opacity > 0 && !this.activities?.scroll.visible, 'expected uncovered grid');
        check(display._grid.nPages >= 3 && display._grid.currentPage === 0, 'expected first of three pages');
        for (const page of [1, 0, 2])
            await this.clickPage(display, page);
    }

    disable() {
        if (this.timer)
            GLib.Source.remove(this.timer);
        this.timer = 0;
        this.activities?.destroy();
        this.activities = this.mouse = null;
    }
}
