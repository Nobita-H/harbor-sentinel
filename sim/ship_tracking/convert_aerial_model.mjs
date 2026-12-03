import { execFileSync } from 'node:child_process';
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const [, , input, output, ktx, packages] = process.argv;
const require = createRequire(join(resolve(packages), 'package.json'));
const load = (name) => import(pathToFileURL(require.resolve(name)).href);
const [{ NodeIO }, { ALL_EXTENSIONS }, { dequantize }, { MeshoptDecoder }] = await Promise.all([
    load('@gltf-transform/core'),
    load('@gltf-transform/extensions'),
    load('@gltf-transform/functions'),
    load('meshoptimizer'),
]);

await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS)
    .registerDependencies({ 'meshopt.decoder': MeshoptDecoder });
const document = await io.read(input);
const workspace = await mkdtemp(join(tmpdir(), 'harbor-glb-'));
try {
    for (const texture of document.getRoot().listTextures()) {
        if (texture.getMimeType() !== 'image/ktx2') continue;
        const source = join(workspace, 'source.ktx2');
        const decoded = join(workspace, 'decoded.png');
        await writeFile(source, texture.getImage());
        execFileSync(ktx, ['extract', '--transcode', 'rgba8', source, decoded]);
        texture.setImage(await readFile(decoded)).setMimeType('image/png').setURI('');
    }
    for (const extension of document.getRoot().listExtensionsUsed()) {
        if (['KHR_texture_basisu', 'EXT_meshopt_compression'].includes(extension.extensionName)) {
            extension.dispose();
        }
    }
    await document.transform(dequantize());
    await io.write(output, document);
} finally {
    await rm(workspace, { recursive: true, force: true });
}
