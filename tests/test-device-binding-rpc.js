'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('htdocs/luci-static/resources/view/tvguard/settings.js', 'utf8');
const start = source.indexOf('            function action(apply){');
const end = source.indexOf('\n            return E(', start);
assert(start >= 0 && end > start);
const calls = [];
let reloads = 0;
const result = {};
const context = {
    dev: {value: 'br-lan'}, mode: {value: 'mac'}, value: {value: 'B0-41-1D-65-8B-94'},
    result, window: {confirm: () => true, location: {reload: () => reloads++}},
    fs: {exec: (path, args) => {
        assert(fs.existsSync('.' + '/root' + path), 'Missing packaged executable: ' + path);
        calls.push([path, ...args]);
        return Promise.resolve({code: 0, stdout: '192.168.101.76'});
    }}
};
const action = vm.runInNewContext(source.slice(start, end) + '\n action;', context);
(async () => {
    await action(false);
    await action(true);
    assert.deepEqual(calls, [
        ['/usr/libexec/tvguard-status', 'check', 'br-lan', 'mac', 'b0:41:1d:65:8b:94'],
        ['/usr/libexec/tvguardctl', 'bind', 'br-lan', 'mac', 'b0:41:1d:65:8b:94']
    ]);
    assert.equal(reloads, 1);
    console.log('PASS: binding buttons call real packaged check and mutation endpoints');
})().catch(err => { console.error(err); process.exitCode = 1; });
