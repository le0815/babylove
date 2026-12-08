import {createServer} from 'vite';
const s=await createServer({cacheDir:new URL('./.vite',import.meta.url).pathname,server:{hmr:false,watch:null,host:'127.0.0.1',port:4181,strictPort:true}}); await s.listen();s.printUrls();
