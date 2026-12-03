// npm install --no-save gltf-validator@2.0.0-dev.3.10
const fs = require('node:fs/promises')
const path = require('node:path')
const validator = require('gltf-validator')

async function main() {
  const reports = []
  for (const input of process.argv.slice(2)) {
    const bytes = new Uint8Array(await fs.readFile(input))
    const report = await validator.validateBytes(bytes, {
      uri: path.basename(input),
      externalResourceFunction: async (uri) =>
        new Uint8Array(await fs.readFile(path.join(path.dirname(input), decodeURI(uri)))),
    })
    const { numErrors, numWarnings, numInfos, messages } = report.issues
    reports.push({ file: path.basename(path.dirname(input)) + '/' + path.basename(input),
      validatorVersion: report.validatorVersion, numErrors, numWarnings, numInfos,
      codes: [...new Set(messages.map(m => m.code))] })
    if (numErrors || numWarnings) process.exitCode = 1
  }
  console.log(JSON.stringify(reports, null, 2))
}
main().catch(error => { console.error(error); process.exitCode = 1 })
