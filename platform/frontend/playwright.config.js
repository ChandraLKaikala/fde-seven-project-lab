import {defineConfig} from '@playwright/test';
export default defineConfig({
 testDir:'./tests',timeout:90000,
 ...(process.env.FDE_TEST_URL?{}:{webServer:{command:'npx vite preview --host 127.0.0.1 --port 4173',url:'http://127.0.0.1:4173/',reuseExistingServer:false}}),
 use:{headless:true,viewport:{width:1280,height:900},launchOptions:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE?{executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE}:{}}
})
