import React, { useState, useEffect } from 'react';
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import { Layout, Menu, theme, notification } from 'antd';
import {
  DashboardOutlined,
  LineChartOutlined,
  AlertOutlined,
  SettingOutlined,
  BellOutlined
} from '@ant-design/icons';
import Dashboard from './components/Dashboard';
import Analytics from './components/Analytics';
import Alerts from './components/Alerts';
import Settings from './components/Settings';
import io from 'socket.io-client';
import './App.css';

const { Header, Sider, Content } = Layout;

function App() {
  const [collapsed, setCollapsed] = useState(false);
  const [activeKey, setActiveKey] = useState('dashboard');
  const [alerts, setAlerts] = useState([]);
  const [socket, setSocket] = useState(null);
  const {
    token: { colorBgContainer },
  } = theme.useToken();

  useEffect(() => {
    // Connect to WebSocket for real-time updates
    const newSocket = io(process.env.REACT_APP_WS_URL || 'ws://localhost:8000');
    setSocket(newSocket);

    newSocket.on('connect', () => {
      console.log('Connected to server');
    });

    newSocket.on('alert', (alert) => {
      setAlerts(prev => [alert, ...prev.slice(0, 9)]); // Keep last 10 alerts
      notification.warning({
        message: 'New Alert',
        description: alert.message,
        placement: 'topRight',
      });
    });

    newSocket.on('model_update', (data) => {
      notification.info({
        message: 'Model Update',
        description: data.message,
        placement: 'topRight',
      });
    });

    return () => newSocket.close();
  }, []);

  const menuItems = [
    {
      key: 'dashboard',
      icon: <DashboardOutlined />,
      label: 'Dashboard',
    },
    {
      key: 'analytics',
      icon: <LineChartOutlined />,
      label: 'Analytics',
    },
    {
      key: 'alerts',
      icon: <AlertOutlined />,
      label: `Alerts ${alerts.length > 0 ? `(${alerts.length})` : ''}`,
    },
    {
      key: 'settings',
      icon: <SettingOutlined />,
      label: 'Settings',
    },
  ];

  return (
    <Router>
      <Layout style={{ minHeight: '100vh' }}>
        <Sider trigger={null} collapsible collapsed={collapsed}>
          <div className="demo-logo-vertical" style={{ 
            height: 32, 
            margin: 16, 
            background: 'rgba(255, 255, 255, 0.3)',
            borderRadius: 6,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            color: 'white',
            fontWeight: 'bold'
          }}>
            {collapsed ? 'FD' : 'Fraud Detection'}
          </div>
          <Menu
            theme="dark"
            mode="inline"
            selectedKeys={[activeKey]}
            items={menuItems}
            onClick={({ key }) => setActiveKey(key)}
          />
        </Sider>
        <Layout>
          <Header
            style={{
              padding: 0,
              background: colorBgContainer,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              paddingRight: 24
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center' }}>
              <button
                type="button"
                onClick={() => setCollapsed(!collapsed)}
                style={{
                  fontSize: '16px',
                  width: 64,
                  height: 64,
                  border: 'none',
                  background: 'transparent',
                  cursor: 'pointer'
                }}
              >
                {collapsed ? '☰' : '☰'}
              </button>
              <h1 style={{ margin: 0, marginLeft: 16 }}>
                Credit Card Fraud Detection System
              </h1>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
              <BellOutlined style={{ fontSize: 18 }} />
              <span style={{ fontWeight: 500 }}>Admin</span>
            </div>
          </Header>
          <Content
            style={{
              margin: '24px 16px',
              padding: 24,
              minHeight: 280,
              background: colorBgContainer,
            }}
          >
            <Routes>
              <Route path="/" element={<Dashboard />} />
              <Route path="/dashboard" element={<Dashboard />} />
              <Route path="/analytics" element={<Analytics />} />
              <Route path="/alerts" element={<Alerts alerts={alerts} />} />
              <Route path="/settings" element={<Settings />} />
            </Routes>
          </Content>
        </Layout>
      </Layout>
    </Router>
  );
}

export default App;
