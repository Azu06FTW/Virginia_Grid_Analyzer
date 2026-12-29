import { toCsv } from './growth.js'

export default function DownloadCsv({ rows, columns, name }) {
  function download() {
    const link = document.createElement('a')
    link.href = URL.createObjectURL(new Blob([toCsv(rows, columns)], { type: 'text/csv' }))
    link.download = name
    link.click()
    setTimeout(() => URL.revokeObjectURL(link.href), 1000)
  }
  return <button type="button" onClick={download}>Download as CSV</button>
}
