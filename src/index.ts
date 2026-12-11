import {
  JupyterFrontEnd,
  JupyterFrontEndPlugin
} from '@jupyterlab/application';

const plugin: JupyterFrontEndPlugin<void> = {
  id: 'jupyter_lab_error_dashboard:plugin',
  description: 'Juxl xAPI Receiver & Normalizer Backend Extension',
  autoStart: true,
  activate: (_app: JupyterFrontEnd) => {
    console.log('jupyter_lab_error_dashboard backend extension active');
  }
};

export default plugin;



// import {
//   JupyterFrontEnd,
//   JupyterFrontEndPlugin
// } from '@jupyterlab/application';
// import { ICommandPalette, MainAreaWidget } from '@jupyterlab/apputils';
// import { ILauncher } from '@jupyterlab/launcher';
// import { INotebookTracker } from '@jupyterlab/notebook';
// import { bugIcon } from '@jupyterlab/ui-components';
// import { attachDirectExecutionListener } from './capture';
// import { ErrorDashboardWidget } from './widget';

// const COMMAND_ID = 'jupyter-lab-error-dashboard:open';

// const plugin: JupyterFrontEndPlugin<void> = {
//   id: 'jupyter_lab_error_dashboard:plugin',
//   description: 'Pedagogical Python Error Dashboard for JupyterLab',
//   autoStart: true,
//   requires: [INotebookTracker],
//   optional: [ICommandPalette, ILauncher],
//   activate: (
//     app: JupyterFrontEnd,
//     notebookTracker: INotebookTracker,
//     palette: ICommandPalette | null,
//     launcher: ILauncher | null
//   ) => {
//     console.log(
//       'JupyterLab extension jupyter_lab_error_dashboard is activated!'
//     );

//     let widget: MainAreaWidget<ErrorDashboardWidget> | null = null;

//     attachDirectExecutionListener(notebookTracker, () => {
//       if (widget && !widget.isDisposed) {
//         widget.content.triggerRefresh();
//       }
//     });

//     app.commands.addCommand(COMMAND_ID, {
//       label: 'Open Python Error Dashboard',
//       caption: 'Open the Pedagogical Python Error Dashboard',
//       icon: bugIcon,
//       execute: () => {
//         if (!widget || widget.isDisposed) {
//           const content = new ErrorDashboardWidget();
//           widget = new MainAreaWidget({ content });
//           widget.id = 'jp-python-error-dashboard';
//           widget.title.label = 'Python Error Dashboard';
//           widget.title.icon = bugIcon;
//           widget.title.closable = true;
//         }
//         if (!widget.isAttached) {
//           app.shell.add(widget, 'main');
//         }
//         widget.content.triggerRefresh();
//         app.shell.activateById(widget.id);
//       }
//     });

//     if (palette) {
//       palette.addItem({
//         command: COMMAND_ID,
//         category: 'Pedagogical Tools'
//       });
//     }

//     if (launcher) {
//       launcher.add({
//         command: COMMAND_ID,
//         category: 'Other',
//         rank: 1
//       });
//     }
//   }
// };

// export default plugin;



// import {
//   JupyterFrontEnd,
//   JupyterFrontEndPlugin
// } from '@jupyterlab/application';

// import { ISettingRegistry } from '@jupyterlab/settingregistry';

// import { requestAPI } from './request';

// /**
//  * Initialization data for the jupyter_lab_error_dashboard extension.
//  */
// const plugin: JupyterFrontEndPlugin<void> = {
//   id: 'jupyter_lab_error_dashboard:plugin',
//   description: 'Pedagogical Python error Dashboard for JupyterLab',
//   autoStart: true,
//   optional: [ISettingRegistry],
//   activate: (
//     app: JupyterFrontEnd,
//     settingRegistry: ISettingRegistry | null
//   ) => {
//     console.log(
//       'JupyterLab extension jupyter_lab_error_dashboard is activated!'
//     );

//     if (settingRegistry) {
//       settingRegistry
//         .load(plugin.id)
//         .then(settings => {
//           console.log(
//             'jupyter_lab_error_dashboard settings loaded:',
//             settings.composite
//           );
//         })
//         .catch(reason => {
//           console.error(
//             'Failed to load settings for jupyter_lab_error_dashboard.',
//             reason
//           );
//         });
//     }

//     requestAPI<any>('get-example', app.serviceManager.serverSettings)
//       .then(data => {
//         console.log(data);
//       })
//       .catch(reason => {
//         console.error(
//           `The jupyter_lab_error_dashboard server extension appears to be missing.\n${reason}`
//         );
//       });
//   }
// };

// export default plugin;
