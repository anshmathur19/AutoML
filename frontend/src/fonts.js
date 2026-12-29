// The two fonts as data URLs, so the downloaded report looks right offline.
// Loaded only when someone downloads a report.
import head from '@fontsource-variable/bricolage-grotesque/files/bricolage-grotesque-latin-wght-normal.woff2?inline'
import body from '@fontsource-variable/instrument-sans/files/instrument-sans-latin-wght-normal.woff2?inline'

const face = (family, url) =>
  `@font-face { font-family: '${family}'; font-weight: 200 800; src: url(${url}) format('woff2'); }`

export default face('Bricolage Grotesque Variable', head) + face('Instrument Sans Variable', body)
