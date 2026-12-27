export function download(url: string, fileName: string, extension = 'pdf') {
  const link = document.createElement('a')
  link.href = url
  link.download = `${fileName.replace(/[^\w-]/g, '-')}.${extension}`
  link.click()
}
