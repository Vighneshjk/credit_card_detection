import React, { useState, useEffect } from 'react';
import { Card, Row, Col, Statistic, Progress, Table, Tag, Button, Space, Tooltip, Alert, Spin } from 'antd';
import { 
  ShieldOutlined, 
  AlertOutlined, 
  CheckCircleOutlined, 
  ExclamationCircleOutlined,
  ReloadOutlined,
  TrendingUpOutlined,
  TrendingDownOutlined,
  InfoCircleOutlined
} from '@ant-design/icons';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip as RechartsTooltip, ResponsiveContainer, AreaChart, Area, BarChart, Bar } from 'recharts';
import axios from 'axios';
import moment from 'moment';
import io from 'socket.io-client';

const RealTimeDashboard = () => {
  const [stats, setStats] = useState({
    totalTransactions: 0,
    fraudTransactions: 0,
    fraudRate: 0,
    modelAccuracy: 0,
    avgResponseTime: 0,
    alertsCount: 0,
    activeInstances: 0,
    systemLoad: 0
  });

  const [recentTransactions, setRecentTransactions] = useState([]);
  const [timeSeriesData, setTimeSeriesData] = useState([]);
  const [fraudDistribution, setFraudDistribution] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [systemMetrics, setSystemMetrics] = useState([]);
  const [loading, setLoading] = useState(false);
  const [socket, setSocket] = useState(null);
  const [lastUpdate, setLastUpdate] = useState(null);
  const [connectionStatus, setConnectionStatus] = useState('disconnected');

  // Initialize WebSocket connection
  useEffect(() => {
    const newSocket = io(process.env.REACT_APP_WS_URL || 'ws://localhost:8000');
    setSocket(newSocket);

    newSocket.on('connect', () => {
      console.log('Connected to WebSocket server');
      setConnectionStatus('connected');
    });

    newSocket.on('disconnect', () => {
      console.log('Disconnected from WebSocket server');
      setConnectionStatus('disconnected');
    });

    newSocket.on('transaction_update', (data) => {
      setRecentTransactions(prev => [data, ...prev.slice(0, 9)]);
      updateStats(data);
    });

    newSocket.on('alert', (alert) => {
      setAlerts(prev => [alert, ...prev.slice(0, 4)]);
    });

    newSocket.on('metrics_update', (metrics) => {
      setStats(prev => ({ ...prev, ...metrics }));
      setSystemMetrics(prev => [...prev.slice(-19), { ...metrics, timestamp: moment().format('HH:mm:ss') }]);
    });

    newSocket.on('system_status', (status) => {
      setStats(prev => ({ ...prev, ...status }));
    });

    return () => newSocket.close();
  }, []);

  // Fetch initial data
  const fetchDashboardData = async () => {
    setLoading(true);
    try {
      // Fetch dashboard statistics
      const statsResponse = await axios.get('/api/dashboard/stats');
      setStats(statsResponse.data);

      // Fetch recent transactions
      const transactionsResponse = await axios.get('/api/dashboard/recent-transactions');
      setRecentTransactions(transactionsResponse.data);

      // Fetch time series data
      const timeSeriesResponse = await axios.get('/api/dashboard/time-series');
      setTimeSeriesData(timeSeriesResponse.data);

      // Fetch fraud distribution
      const distributionResponse = await axios.get('/api/dashboard/fraud-distribution');
      setFraudDistribution(distributionResponse.data);

      // Fetch alerts
      const alertsResponse = await axios.get('/api/alerts/recent');
      setAlerts(alertsResponse.data);

      // Fetch system metrics
      const metricsResponse = await axios.get('/api/metrics');
      setSystemMetrics(metricsResponse.data.history || []);

      setLastUpdate(moment());
    } catch (error) {
      console.error('Error fetching dashboard data:', error);
    } finally {
      setLoading(false);
    }
  };

  // Update stats based on new transaction
  const updateStats = (transaction) => {
    setStats(prev => ({
      ...prev,
      totalTransactions: prev.totalTransactions + 1,
      fraudTransactions: prev.fraudTransactions + (transaction.isFraud ? 1 : 0),
      fraudRate: prev.fraudTransactions + (transaction.isFraud ? 1 : 0) / (prev.totalTransactions + 1)
    }));
  };

  // Auto-refresh data
  useEffect(() => {
    fetchDashboardData();
    const interval = setInterval(fetchDashboardData, 30000); // Refresh every 30 seconds
    return () => clearInterval(interval);
  }, []);

  // Transaction columns
  const transactionColumns = [
    {
      title: 'Time',
      dataIndex: 'timestamp',
      key: 'timestamp',
      render: (timestamp) => moment(timestamp).format('HH:mm:ss'),
      sorter: (a, b) => moment(a.timestamp).unix() - moment(b.timestamp).unix(),
    },
    {
      title: 'Amount',
      dataIndex: 'amount',
      key: 'amount',
      render: (amount) => `$${amount.toFixed(2)}`,
      sorter: (a, b) => a.amount - b.amount,
    },
    {
      title: 'Risk Score',
      dataIndex: 'fraudProbability',
      key: 'fraudProbability',
      render: (probability) => (
        <Progress 
          percent={probability * 100} 
          size="small" 
          status={probability > 0.7 ? 'exception' : probability > 0.3 ? 'active' : 'success'}
          format={() => `${(probability * 100).toFixed(1)}%`}
        />
      ),
      sorter: (a, b) => a.fraudProbability - b.fraudProbability,
    },
    {
      title: 'Status',
      dataIndex: 'isFraud',
      key: 'isFraud',
      render: (isFraud) => (
        <Tag color={isFraud ? 'red' : 'green'} icon={isFraud ? <ExclamationCircleOutlined /> : <CheckCircleOutlined />}>
          {isFraud ? 'FRAUD' : 'LEGITIMATE'}
        </Tag>
      ),
      filters: [
        { text: 'Legitimate', value: false },
        { text: 'Fraud', value: true },
      ],
      onFilter: (value, record) => record.isFraud === value,
    },
    {
      title: 'Action',
      key: 'action',
      render: (_, record) => (
        <Space size="middle">
          <Button size="small" type="link">Details</Button>
          {record.isFraud && <Button size="small" type="link" danger>Block</Button>}
        </Space>
      ),
    },
  ];

  // Alert columns
  const alertColumns = [
    {
      title: 'Time',
      dataIndex: 'timestamp',
      key: 'timestamp',
      render: (timestamp) => moment(timestamp).fromNow(),
    },
    {
      title: 'Severity',
      dataIndex: 'severity',
      key: 'severity',
      render: (severity) => (
        <Tag color={severity === 'critical' ? 'red' : severity === 'warning' ? 'orange' : 'blue'}>
          {severity.toUpperCase()}
        </Tag>
      ),
    },
    {
      title: 'Message',
      dataIndex: 'message',
      key: 'message',
      ellipsis: true,
    },
  ];

  const COLORS = ['#52c41a', '#ff4d4f'];

  return (
    <div>
      {/* Connection Status */}
      <div style={{ marginBottom: 16 }}>
        <Alert
          message={`WebSocket Status: ${connectionStatus}`}
          description={connectionStatus === 'connected' ? 'Real-time updates are active' : 'Real-time updates are disconnected'}
          type={connectionStatus === 'connected' ? 'success' : 'warning'}
          showIcon
          action={
            <Button size="small" onClick={fetchDashboardData} loading={loading}>
              <ReloadOutlined /> Refresh
            </Button>
          }
        />
      </div>

      {/* Main Statistics */}
      <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
        <Col span={4}>
          <Card>
            <Statistic
              title="Total Transactions"
              value={stats.totalTransactions}
              prefix={<ShieldOutlined />}
              valueStyle={{ color: '#1890ff' }}
              suffix={
                <span style={{ fontSize: '14px', color: '#8c8c8c' }}>
                  {stats.totalTransactions > 0 && <TrendingUpOutlined style={{ color: '#52c41a' }} />}
                </span>
              }
            />
          </Card>
        </Col>
        <Col span={4}>
          <Card>
            <Statistic
              title="Fraud Transactions"
              value={stats.fraudTransactions}
              prefix={<AlertOutlined />}
              valueStyle={{ color: '#ff4d4f' }}
              suffix={
                <span style={{ fontSize: '14px', color: '#8c8c8c' }}>
                  {stats.fraudTransactions > 0 && <TrendingUpOutlined style={{ color: '#ff4d4f' }} />}
                </span>
              }
            />
          </Card>
        </Col>
        <Col span={4}>
          <Card>
            <Statistic
              title="Fraud Rate"
              value={stats.fraudRate * 100}
              precision={3}
              suffix="%"
              prefix={<ExclamationCircleOutlined />}
              valueStyle={{ color: stats.fraudRate > 0.01 ? '#ff4d4f' : '#52c41a' }}
            />
          </Card>
        </Col>
        <Col span={4}>
          <Card>
            <Statistic
              title="Model Accuracy"
              value={stats.modelAccuracy * 100}
              precision={2}
              suffix="%"
              prefix={<CheckCircleOutlined />}
              valueStyle={{ color: '#52c41a' }}
            />
          </Card>
        </Col>
        <Col span={4}>
          <Card>
            <Statistic
              title="Avg Response Time"
              value={stats.avgResponseTime}
              precision={3}
              suffix="s"
              prefix={<InfoCircleOutlined />}
              valueStyle={{ color: stats.avgResponseTime > 1.0 ? '#ff4d4f' : '#52c41a' }}
            />
          </Card>
        </Col>
        <Col span={4}>
          <Card>
            <Statistic
              title="Active Instances"
              value={stats.activeInstances}
              prefix={<InfoCircleOutlined />}
              valueStyle={{ color: '#1890ff' }}
            />
          </Card>
        </Col>
      </Row>

      {/* Charts Row */}
      <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
        <Col span={16}>
          <Card 
            title={
              <span>
                Real-time Transaction Volume
                <Tooltip title="Last 60 seconds of transaction data">
                  <InfoCircleOutlined style={{ marginLeft: 8 }} />
                </Tooltip>
              </span>
            }
            extra={
              <Space>
                <span style={{ fontSize: '12px', color: '#8c8c8c' }}>
                  Last update: {lastUpdate ? lastUpdate.format('HH:mm:ss') : 'Never'}
                </span>
                <Button icon={<ReloadOutlined />} onClick={fetchDashboardData} loading={loading} size="small">
                  Refresh
                </Button>
              </Space>
            }
          >
            <ResponsiveContainer width="100%" height={300}>
              <AreaChart data={timeSeriesData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="time" />
                <YAxis />
                <RechartsTooltip />
                <Area type="monotone" dataKey="legitimate" stroke="#52c41a" fill="#52c41a" fillOpacity={0.3} />
                <Area type="monotone" dataKey="fraud" stroke="#ff4d4f" fill="#ff4d4f" fillOpacity={0.3} />
              </AreaChart>
            </ResponsiveContainer>
          </Card>
        </Col>
        <Col span={8}>
          <Card title="Fraud Distribution">
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={fraudDistribution}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="name" />
                <YAxis />
                <RechartsTooltip />
                <Bar dataKey="value" fill="#1890ff" />
              </BarChart>
            </ResponsiveContainer>
          </Card>
        </Col>
      </Row>

      {/* System Metrics */}
      <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
        <Col span={24}>
          <Card title="System Performance Metrics">
            <ResponsiveContainer width="100%" height={200}>
              <LineChart data={systemMetrics}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="timestamp" />
                <YAxis />
                <RechartsTooltip />
                <Line type="monotone" dataKey="avgResponseTime" stroke="#ff7300" strokeWidth={2} name="Response Time (s)" />
                <Line type="monotone" dataKey="systemLoad" stroke="#8884d8" strokeWidth={2} name="System Load (%)" />
              </LineChart>
            </ResponsiveContainer>
          </Card>
        </Col>
      </Row>

      {/* Recent Transactions and Alerts */}
      <Row gutter={[16, 16]}>
        <Col span={16}>
          <Card 
            title="Recent Transactions"
            extra={
              <Space>
                <span style={{ fontSize: '12px', color: '#8c8c8c' }}>
                  Live updates {connectionStatus === 'connected' ? '🟢' : '🔴'}
                </span>
                <Button icon={<ReloadOutlined />} onClick={fetchDashboardData} loading={loading} size="small">
                  Refresh
                </Button>
              </Space>
            }
          >
            <Table
              columns={transactionColumns}
              dataSource={recentTransactions}
              rowKey="id"
              pagination={{ pageSize: 10 }}
              loading={loading}
              scroll={{ x: 800 }}
              size="small"
            />
          </Card>
        </Col>
        <Col span={8}>
          <Card 
            title="Recent Alerts"
            extra={
              <Button icon={<ReloadOutlined />} onClick={fetchDashboardData} loading={loading} size="small">
                Refresh
              </Button>
            }
          >
            <Table
              columns={alertColumns}
              dataSource={alerts}
              rowKey="id"
              pagination={false}
              loading={loading}
              size="small"
              scroll={{ y: 300 }}
            />
          </Card>
        </Col>
      </Row>
    </div>
  );
};

export default RealTimeDashboard;
