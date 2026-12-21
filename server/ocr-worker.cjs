// Portable local Tesseract for machines without the native CLI.
const {createWorker,PSM}=require('tesseract.js')
const {langPath}=require('@tesseract.js-data/eng')
async function run(){
  const input=[]
  for await(const chunk of process.stdin) input.push(chunk)
  const worker=await createWorker('eng',1,{langPath,cacheMethod:'none'})
  try{
    await worker.setParameters({tessedit_pageseg_mode:PSM.SINGLE_BLOCK})
    const result=await worker.recognize(Buffer.concat(input))
    process.stdout.write(result.data.text)
  }finally{await worker.terminate()}
}
run().catch(()=>{process.exitCode=1})

