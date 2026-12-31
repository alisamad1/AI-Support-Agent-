import { Component, type ReactNode } from "react";

interface Props {
    children: ReactNode;
}
interface State {
    error: Error | null;
}

export class ErrorBoundary extends Component<Props, State> {
    state: State = {error: null };
    
    static getDerivedStateFromError(error: Error): State {
        return { error };
    }

    render() {
        if (this.state.error) {
            return (
                <div className = "flex min-h-screen items-center justify-center bg-slate-950 p-6 text-slate-100" >
                    <div className = "max-w-lg rounded-2xl border border-rose-500/40 bg-slate-900 p-6">
                    <h2 className="text-base font-semibold text-rose-300">UI Render Error</h2>
                    <pre className="mt-3 overflow-auto rounded-lg bg-slate-950 p-3 text-xs text-rose-200">
                        {this.state.error.message}
                    </pre>
                    <button
                        type="button"
                        onClick={() => this.setState({ error: null })}
                        className="mt-4 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-medium text-white hover:bg-indigo-500"
                        >
                        Retry Render
                    </button>
                    </div>
                </div>
            );
        }
        return this.props.children;
    }
}
