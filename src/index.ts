/**
 * src/index.ts
 * ------------
 * Activates the Pedagogical Python Error Dashboard extension, registers
 * the Launcher card & Command Palette item, and attaches Megane's live
 * notebook execution listener (`attachDirectExecutionListener`).
 */

import {
  JupyterFrontEnd,
  JupyterFrontEndPlugin
} from '@jupyterlab/application';
import { ICommandPalette, MainAreaWidget } from '@jupyterlab/apputils';
import { ILauncher } from '@jupyterlab/launcher';
import { INotebookTracker } from '@jupyterlab/notebook';
import { bugIcon } from '@jupyterlab/ui-components';
import { attachDirectExecutionListener } from './live_capture';
import { ErrorDashboardWidget } from './dashboard_layout';

const COMMAND_ID = 'jupyter-lab-error-dashboard:open';

const plugin: JupyterFrontEndPlugin<void> = {
  id: 'jupyter_lab_error_dashboard:plugin',
  description: 'Pedagogical Python Error Dashboard for JupyterLab',
  autoStart: true,
  requires: [INotebookTracker],
  optional: [ICommandPalette, ILauncher],
  activate: (
    app: JupyterFrontEnd,
    notebookTracker: INotebookTracker,
    palette: ICommandPalette | null,
    launcher: ILauncher | null
  ) => {
    console.log(
      'JupyterLab extension jupyter_lab_error_dashboard is activated!'
    );

    let widget: MainAreaWidget<ErrorDashboardWidget> | null = null;

    // Attach Megane's live notebook execution listener on startup
    attachDirectExecutionListener(notebookTracker, () => {
      if (widget && !widget.isDisposed) {
        widget.content.triggerRefresh();
      }
    });

    app.commands.addCommand(COMMAND_ID, {
      label: 'Open Python Error Dashboard',
      caption: 'Open the Pedagogical Python Error Dashboard',
      icon: bugIcon,
      execute: () => {
        
        if (!widget || widget.isDisposed) {

          const content = new ErrorDashboardWidget();
          widget = new MainAreaWidget({ content });
          widget.id = 'jp-python-error-dashboard';
          widget.title.label = 'Python Error Dashboard';
          widget.title.icon = bugIcon;
          widget.title.closable = true;
        }
        if (!widget.isAttached) {
          app.shell.add(widget, 'main');
        }
        widget.content.triggerRefresh();
        app.shell.activateById(widget.id);
      }
    });

    if (palette) {
      palette.addItem({
        command: COMMAND_ID,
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

