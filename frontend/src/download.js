const escape = (text) => text.replace(/[&<>"]/g, (c) => `&#${c.charCodeAt(0)};`)

// One file with its styles inside and no links, so it opens without a connection.
export function reportHtml(title, body, css) {
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>${escape(title)}</title>
<style>${css}
@media screen { body { max-width: 68rem; margin: 2rem auto; padding: 0 1rem; } }</style>
</head>
<body>${body}</body>
</html>`
}

export function download(filename, html) {
  const link = document.createElement('a')
  link.href = URL.createObjectURL(new Blob([html], { type: 'text/html' }))
  link.download = filename
  link.click()
  URL.revokeObjectURL(link.href)
}
