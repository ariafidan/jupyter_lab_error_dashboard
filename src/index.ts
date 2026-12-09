import {
  JupyterFrontEnd,
  JupyterFrontEndPlugin
} from '@jupyterlab/application';

import { ISettingRegistry } from '@jupyterlab/settingregistry';

import { requestAPI } from './request';

/**
 * Initialization data for the jupyter_lab_error_dashboard extension.
 */
const plugin: JupyterFrontEndPlugin<void> = {
  id: 'jupyter_lab_error_dashboard:plugin',
  description: 'Pedagogical Python error Dashboard for JupyterLab',
  autoStart: true,
  optional: [ISettingRegistry],
  activate: (
    app: JupyterFrontEnd,
    settingRegistry: ISettingRegistry | null
  ) => {
    console.log(
      'JupyterLab extension jupyter_lab_error_dashboard is activated!'
    );

    if (settingRegistry) {
      settingRegistry
        .load(plugin.id)
        .then(settings => {
          console.log(
            'jupyter_lab_error_dashboard settings loaded:',
            settings.composite
          );
        })
        .catch(reason => {
          console.error(
            'Failed to load settings for jupyter_lab_error_dashboard.',
            reason
          );
        });
    }

    requestAPI<any>('get-example', app.serviceManager.serverSettings)
      .then(data => {
        console.log(data);
      })
      .catch(reason => {
        console.error(
          `The jupyter_lab_error_dashboard server extension appears to be missing.\n${reason}`
        );
      });
  }
};

export default plugin;
