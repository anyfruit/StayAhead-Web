import React, { useRef } from 'react'

export default function FileDropZone({ multiple = false, accept = '.csv', onFiles }) {
  const inputRef = useRef(null)

  function handleFiles(fileList) {
    const files = Array.from(fileList || [])
    if (!files.length) return
    onFiles(files)
  }

  return (
    <div
      className="border-2 border-dashed rounded-lg p-6 bg-white text-center hover:bg-slate-50 cursor-pointer"
      onClick={() => inputRef.current?.click()}
      onDragOver={(e) => e.preventDefault()}
      onDrop={(e) => {
        e.preventDefault()
        handleFiles(e.dataTransfer.files)
      }}
    >
      <input
        ref={inputRef}
        type="file"
        multiple={multiple}
        accept={accept}
        className="hidden"
        onChange={(e) => handleFiles(e.target.files)}
      />
      <div className="text-slate-700">
        <div className="font-medium">Drop CSV {multiple ? 'files' : 'file'} here</div>
        <div className="text-sm text-slate-500">or click to select</div>
      </div>
    </div>
  )
}
