const {defineConfig}=require('@playwright/test');
const external=process.env.RULEMAKER_BASE_URL;
module.exports=defineConfig({
 testDir:'./tests/browser',timeout:180000,workers:1,retries:0,
 use:{baseURL:external||'http://127.0.0.1:8093',viewport:{width:1440,height:1050},trace:'retain-on-failure'},
 reporter:[['list'],['json',{outputFile:'.local/browser-results.json'}]],
 webServer:external?undefined:{command:'PORT=8093 python3 -m app.server',url:'http://127.0.0.1:8093/health',reuseExistingServer:false,timeout:30000}
});
