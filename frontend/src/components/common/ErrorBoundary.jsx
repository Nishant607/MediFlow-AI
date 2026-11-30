import React from 'react';
import { HeartPulse, RefreshCw, Home, AlertCircle, ArrowLeft } from 'lucide-react';

class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null, errorInfo: null };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }

  componentDidCatch(error, errorInfo) {
    console.error('MediFlow ErrorBoundary caught an unhandled error:', error, errorInfo);
    this.setState({ errorInfo });
  }

  componentDidMount() {
    window.addEventListener('popstate', this.handleReset);
  }

  componentWillUnmount() {
    window.removeEventListener('popstate', this.handleReset);
  }

  handleReset = () => {
    if (this.state.hasError) {
      this.setState({ hasError: false, error: null, errorInfo: null });
    }
  };

  handleReload = () => {
    window.location.reload();
  };

  handleGoBack = () => {
    this.setState({ hasError: false, error: null, errorInfo: null });
    if (window.history.length > 1) {
      window.history.back();
    } else {
      this.handleGoDashboard();
    }
  };

  handleGoDashboard = () => {
    this.setState({ hasError: false, error: null, errorInfo: null });
    const path = window.location.pathname;
    if (path.startsWith('/admin')) {
      window.location.href = '/admin/dashboard';
    } else if (path.startsWith('/doctor')) {
      window.location.href = '/doctor/dashboard';
    } else if (path.startsWith('/patient')) {
      window.location.href = '/patient/dashboard';
    } else {
      window.location.href = '/login';
    }
  };

  render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen bg-[#F8FAFC] flex items-center justify-center p-4 sm:p-6 font-sans">
          <div className="bg-white max-w-lg w-full rounded-3xl p-8 sm:p-10 border border-slate-200/90 shadow-clinic-md text-center">
            {/* Header Icon */}
            <div className="w-16 h-16 mx-auto mb-4 rounded-2xl bg-rose-50 border border-rose-100 flex items-center justify-center text-rose-600 shadow-xs">
              <HeartPulse className="w-8 h-8 animate-pulse text-rose-500" />
            </div>

            <h1 className="text-xl sm:text-2xl font-bold text-slate-800 tracking-tight mb-2">
              MediFlow Encountered a Hitch
            </h1>

            <p className="text-sm text-slate-500 leading-relaxed mb-6">
              An unexpected runtime glitch occurred. Don't worry — your clinical data and credentials are completely secure.
            </p>

            {/* Error Message for Debugging */}
            {this.state.error && (
              <div className="bg-slate-50 border border-slate-200 rounded-xl p-3.5 mb-6 text-left">
                <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-700 mb-1">
                  <AlertCircle className="w-3.5 h-3.5 text-rose-500 shrink-0" />
                  <span>Technical Diagnostic:</span>
                </div>
                <p className="text-xs font-mono text-slate-600 break-words">
                  {this.state.error.toString()}
                </p>
              </div>
            )}

            {/* Actions */}
            <div className="flex flex-col sm:flex-row items-center justify-center gap-2.5">
              <button
                type="button"
                onClick={this.handleGoBack}
                className="w-full sm:w-auto inline-flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-xl text-xs font-bold bg-[#005A9C] hover:bg-[#00477D] text-white shadow-sm transition-all"
              >
                <ArrowLeft className="w-3.5 h-3.5" />
                Go Back
              </button>
              <button
                type="button"
                onClick={this.handleReload}
                className="w-full sm:w-auto inline-flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-xl text-xs font-semibold bg-slate-100 hover:bg-slate-200 text-slate-700 transition-colors"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                Reload Page
              </button>
              <button
                type="button"
                onClick={this.handleGoDashboard}
                className="w-full sm:w-auto inline-flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-xl text-xs font-semibold bg-slate-100 hover:bg-slate-200 text-slate-700 transition-colors"
              >
                <Home className="w-3.5 h-3.5" />
                Dashboard
              </button>
            </div>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}

export default ErrorBoundary;
