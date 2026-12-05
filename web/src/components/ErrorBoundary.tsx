import { Component, type ErrorInfo, type ReactNode } from 'react'

/**
 * Contains a failing part of a page so the rest keeps working.
 *
 * Without a boundary, one error during rendering (for example a browser that cannot
 * create a WebGL context for the 3D seat view) unmounts the whole app and leaves a
 * blank page.
 */
export class ErrorBoundary extends Component<
  { fallback: ReactNode; children: ReactNode },
  { failed: boolean }
> {
  state = { failed: false }

  static getDerivedStateFromError(): { failed: boolean } {
    return { failed: true }
  }

  componentDidCatch(error: Error, info: ErrorInfo): void {
    console.warn('Part of the page failed and was replaced by a fallback:', error.message, info.componentStack)
  }

  render(): ReactNode {
    return this.state.failed ? this.props.fallback : this.props.children
  }
}
