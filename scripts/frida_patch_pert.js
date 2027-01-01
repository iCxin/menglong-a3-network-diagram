// In-memory compatibility patch for the verified Menglong MrUse.dll build.
// DLL: MrUse.dll (build-specific; hashes omitted in the sanitized release).
// Offsets +0x6ca0 and +0x5df7 are specific to that build and are checked
// against expected original bytes before any write. Nothing on disk is changed.

function hex(p, n) {
  return Array.from(new Uint8Array(p.readByteArray(n)))
    .map(x => ('0' + x.toString(16)).slice(-2)).join(' ');
}
function same(p, expected) {
  const got = new Uint8Array(p.readByteArray(expected.length));
  return expected.every((b, i) => got[i] === b);
}

let tries = 0;
function patch() {
  const m = Process.findModuleByName('MrUse.dll') || Process.findModuleByName('mruse.dll');
  if (!m) {
    if (tries++ < 300) { setTimeout(patch, 10); return; }
    console.log('MrUse.dll not found; skip compatibility patch.');
    return;
  }
  try {
    const p1 = m.base.add(0x6ca0);
    const p2 = m.base.add(0x5df7);
    const want1 = [0x7c, 0x60, 0x8b, 0x55];
    const want2 = [0x75, 0x09, 0xc7, 0x45];
    console.log('module ' + m.name + ' base=' + m.base + ' before: ' + hex(p1, 4) + ' | ' + hex(p2, 4));
    if (!same(p1, want1) || !same(p2, want2)) {
      console.log('SKIP PATCH: MrUse.dll build differs from a build whose original bytes match want1/want2; ' +
                  'offsets do not match. Use --no-patch and test that build, or install the verified build.');
      return;
    }
    Memory.protect(p1, 0x1000, 'rwx');
    Memory.protect(p2, 0x1000, 'rwx');
    p1.writeByteArray([0xeb, 0x60]);
    p2.writeByteArray([0x90, 0x90]);
    console.log('after:  ' + hex(p1, 4) + ' | ' + hex(p2, 4));
  } catch (e) {
    console.log('patch error: ' + e);
  }
}
patch();
