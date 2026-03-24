import React, { useState, useEffect } from 'react';
import { Card, Row, Col, Statistic, Progress, Table, Tag, Button, Space, Tooltip } from 'antd';
import { 
  ShieldOutlined, 
  AlertOutlined, 
  CheckCircleOutlined, 
  ExclamationCircleOutlined,
  ReloadOutlined
} from '@ant-design/icons';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip as RechartsTooltip, ResponsiveContainer, PieChart, Pie, Cell } from 'recharts';
import axios from 'axios';
import moment from 'moment';

const Dashboard = () => {
  const [stats, setStats] = useState({
    totalTransactions: 0,
    fraudTransactions: 0,
    fraudRate: 0,
    modelAccuracy: 0,
    avgResponseTime: 0,
    alertsCount: 0
  });

  const [recentTransactions, setRecentTransactions] = useState([]);
  const [timeSeriesData, setTimeSeriesData] = useState([]);
  const [fraudDistribution, setFraudDistribution] = useState([]);
  const [loading, setLoading] = useState(false);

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
    } catch (error) {
      console.error('Error fetching dashboard data:', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDashboardData();
    const interval = setInterval(fetchDashboardData, 30000); // Refresh every 30 seconds
    return () => clearInterval(interval);
  }, []);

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
          status={probability > 0.5 ? 'exception' : 'success'}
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

  const COLORS = ['#52c41a', '#ff4d4f'];

  return (
    <div>
      <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
        <Col span={6}>
          <Card>
            <Statistic
              title="Total Transactions"
              value={stats.totalTransactions}
              prefix={<ShieldOutlined />}
              valueStyle={{ color: '#1890ff' }}
            />
          </Card>
        </Col>
        <Col span={6}>
          <Card>
            <Statistic
              title="Fraud Transactions"
              value={stats.fraudTransactions}
              prefix={<AlertOutlined />}
              valueStyle={{ color: '#ff4d4f' }}
            />
          </Card>
        </Col>
        <Col span={6}>
          <Card>
            <Statistic
              title="Fraud Rate"
              value={stats.fraudRate * 100}
              precision={2}
              suffix="%"
              prefix={<ExclamationCircleOutlined />}
              valueStyle={{ color: stats.fraudRate > 0.01 ? '#ff4d4f' : '#52c41a' }}
            />
          </Card>
        </Col>
        <Col span={6}>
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
      </Row>

      <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
        <Col span={16}>
          <Card 
            title="Transaction Volume Over Time"
            extra={<Button icon={<ReloadOutlined />} onClick={fetchDashboardData} loading={loading}>Refresh</Button>}
          >
            <ResponsiveContainer width="100%" height={300}>
              <LineChart data={timeSeriesData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="time" />
                <YAxis />
                <RechartsTooltip />
                <Line type="monotone" dataKey="legitimate" stroke="#52c41a" strokeWidth={2} />
                <Line type="monotone" dataKey="fraud" stroke="#ff4d4f" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </Card>
        </Col>
        <Col span={8}>
          <Card title="Fraud Distribution">
            <ResponsiveContainer width="100%" height={300}>
              <PieChart>
                <Pie
                  data={fraudDistribution}
                  cx="50%"
                  cy="50%"
                  labelLine={false}
                  label={({ name, value }) => `${name}: ${value}`}
                  outerRadius={80}
                  fill="#8884d8"
                  dataKey="value"
                >
                  {fraudDistribution.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                  ))}
                </Pie>
                <RechartsTooltip />
              </PieChart>
            </ResponsiveContainer>
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]}>
        <Col span={24}>
          <Card 
            title="Recent Transactions"
            extra={<Button icon={<ReloadOutlined />} onClick={fetchDashboardData} loading={loading}>Refresh</Button>}
          >
            <Table
              columns={transactionColumns}
              dataSource={recentTransactions}
              rowKey="id"
              pagination={{ pageSize: 10 }}
              loading={loading}
              scroll={{ x: 800 }}
            />
          </Card>
        </Col>
      </Row>
    </div>
  );
};

export default Dashboard;
