import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { ConfigProvider, App as AntdApp } from 'antd'
import zhCN from 'antd/locale/zh_CN'
import App from './App'
import { AuthProvider, TabProvider } from './context'

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <ConfigProvider locale={zhCN}>
      <AntdApp>
        <AuthProvider>
          <TabProvider>
            <BrowserRouter>
              <App />
            </BrowserRouter>
          </TabProvider>
        </AuthProvider>
      </AntdApp>
    </ConfigProvider>
  </React.StrictMode>
)
