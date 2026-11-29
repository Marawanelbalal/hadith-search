import { Component, type ErrorInfo, type ReactNode } from 'react';

interface Props {
  title: string;
  reloadLabel: string;
  children: ReactNode;
}

interface State {
  failed: boolean;
}

/** Keeps one broken page (or a failed lazy chunk) from blanking the whole app. */
class ErrorBoundary extends Component<Props, State> {
  state: State = { failed: false };

  static getDerivedStateFromError(): State {
    return { failed: true };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('Page crashed', error, info.componentStack);
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <main role="alert" className="flex-grow w-full max-w-xl mx-auto px-4 py-16 flex flex-col items-center gap-4 text-center">
        <h1 className="font-display-lg text-2xl text-primary dark:text-dark-primary">{this.props.title}</h1>
        <button
          type="button"
          onClick={() => window.location.reload()}
          className="px-4 py-2 rounded-lg bg-primary dark:bg-dark-primary text-on-primary dark:text-dark-on-primary"
        >
          {this.props.reloadLabel}
        </button>
      </main>
    );
  }
}

export default ErrorBoundary;
