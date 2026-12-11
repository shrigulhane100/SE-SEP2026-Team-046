import { Component } from 'react';
import { AlertTriangle, Home, RotateCcw } from 'lucide-react';
import { Button, Card } from '../ui';

export class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { error: null };
  }

  static getDerivedStateFromError(error) {
    return { error };
  }

  componentDidCatch(error, info) {
    console.error('UI ErrorBoundary caught:', error, info);
  }

  render() {
    if (!this.state.error) return this.props.children;
    const message = this.state.error?.message || 'An unexpected rendering issue occurred.';
    return (
      <div className="min-h-screen hero-bg flex items-center justify-center p-4">
        <Card className="max-w-md w-full text-center grid gap-4">
          <div className="w-12 h-12 rounded-2xl bg-red-100 text-red-600 flex items-center justify-center mx-auto">
            <AlertTriangle size={24} />
          </div>
          <div>
            <h1 className="text-xl font-extrabold">Something went wrong</h1>
            <p className="text-sm text-gray-500 mt-1">
              We prevented a blank screen so you can safely recover.
            </p>
          </div>
          <div className="text-xs text-left bg-ivory rounded-xl p-3 text-gray-600 break-words">
            {message}
          </div>
          <div className="flex flex-wrap justify-center gap-2">
            <Button
              variant="outline"
              onClick={() => {
                this.setState({ error: null });
                window.location.reload();
              }}
            >
              <RotateCcw size={15} /> Reload page
            </Button>
            <Button
              onClick={() => {
                this.setState({ error: null });
                window.location.assign('/');
              }}
            >
              <Home size={15} /> Go home
            </Button>
          </div>
        </Card>
      </div>
    );
  }
}

export default ErrorBoundary;
