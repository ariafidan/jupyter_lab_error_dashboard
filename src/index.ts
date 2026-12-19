/**
 * src/index.ts
 * ------------
 * Registers both UI surfaces in JupyterLab 4:
 *   1. Right-Sidebar Drawer (`LiveCaptureSideWidget`): Docked on the right edge
 *      (`app.shell.add(..., 'right')`) so learners can toggle it in and out
 *      directly beside their active notebook (`Untitled.ipynb`).
 *   2. Main-Area Session Dashboard (`ErrorDashboardWidget`): Opened via the
 *      Launcher, Command Palette, or the sidebar's "Open Full Session Dashboard"
 *      button for full-session analytics, timeline, and backend Juxl logs.
 */

import {
  JupyterFrontEnd,
  JupyterFrontEndPlugin
} from '@jupyterlab/application';
import { ICommandPalette, MainAreaWidget } from '@jupyterlab/apputils';
import { ILauncher } from '@jupyterlab/launcher';
import { INotebookTracker } from '@jupyterlab/notebook';
import { bugDotIcon } from '@jupyterlab/ui-components';
import { bugIcon } from '@jupyterlab/ui-components';
import { attachDirectExecutionListener } from './capture';
import { LiveCaptureSideWidget } from './components/LiveSidePanel';
import { ErrorDashboardWidget } from './dashboard_layout';

const COMMAND_ID = 'jupyter-lab-error-dashboard:open';
const TOGGLE_SIDEBAR_CMD = 'jupyter-lab-error-dashboard:toggle-live-sidebar';

const plugin: JupyterFrontEndPlugin<void> = {
  id: 'jupyter_lab_error_dashboard:plugin',
  description: 'Pedagogical Python Error Dashboard for JupyterLab & Live Notebook Sidebar',
  autoStart: true,
  requires: [INotebookTracker],
  optional: [ICommandPalette, ILauncher],
  activate: (
    app: JupyterFrontEnd,
    notebookTracker: INotebookTracker,
    palette: ICommandPalette | null,
    launcher: ILauncher | null
  ) => {

    let dashboardWidget: MainAreaWidget<ErrorDashboardWidget> | null = null;

     // Helper function to open or focus the full Session Dashboard tab
    const openFullDashboard = () => {
      if (!dashboardWidget || dashboardWidget.isDisposed) {
        const content = new ErrorDashboardWidget();
        dashboardWidget = new MainAreaWidget({ content });
        dashboardWidget.id = 'jp-python-error-dashboard';
        dashboardWidget.title.label = 'Python Error Dashboard';
        dashboardWidget.title.icon = bugIcon;
        dashboardWidget.title.closable = true;
      }
      if (!dashboardWidget.isAttached) {
        app.shell.add(dashboardWidget, 'main');
      }
      dashboardWidget.content.triggerRefresh();
      app.shell.activateById(dashboardWidget.id);
    };

    // 1. Create and dock the collapsible Live Capture drawer in the RIGHT sidebar
    const liveSideWidget = new LiveCaptureSideWidget(
      notebookTracker,
      openFullDashboard
    );
    liveSideWidget.title.icon = bugDotIcon;
    liveSideWidget.title.label = ''; // Icon-only vertical tab on the right edge
    app.shell.add(liveSideWidget, 'right', { rank: 500 });

    // 2. Attach Megane's live notebook execution listener on startup
    attachDirectExecutionListener(notebookTracker, () => {
      if (dashboardWidget && !dashboardWidget.isDisposed) {
        dashboardWidget.content.triggerRefresh();
      }
    });

    // 3. Register command to open the full Session Dashboard tab
    app.commands.addCommand(COMMAND_ID, {
      label: 'Open Python Error Dashboard',
      caption: 'Open the full Pedagogical Python Error Dashboard',
      icon: bugIcon,
      execute: openFullDashboard
    });

        // 4. Register command to toggle the right-hand Live Capture sidebar
    app.commands.addCommand(TOGGLE_SIDEBAR_CMD, {
      label: 'Toggle Live Error Capture Sidebar',
      caption: 'Show or hide the Live Error Capture drawer next to your notebook',
      icon: bugDotIcon,
      execute: () => {
        if (liveSideWidget.isVisible) {
          void app.commands.execute('application:toggle-right-area');
        } else {
          app.shell.activateById(liveSideWidget.id);
        }
      }
    });


    if (palette) {
      palette.addItem({
        command: COMMAND_ID,
        category: 'Pedagogical Tools'
      });
      palette.addItem({
        command: TOGGLE_SIDEBAR_CMD,
        category: 'Pedagogical Tools'
      });
    }

    if (launcher) {
      launcher.add({
        command: COMMAND_ID,
        category: 'Other',
        rank: 1
      });
    }
  }
};

export default plugin;

