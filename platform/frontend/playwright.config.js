import {defineConfig} from '@playwright/test';
export default defineConfig({testDir:'./tests',timeout:60000,webServer:{command:'npx vite preview --host 127.0.0.1 --port 4173',url:'http://127.0.0.1:4173/',reuseExistingServer:false},use:{headless:true,viewport:{width:1280,height:900}}})
