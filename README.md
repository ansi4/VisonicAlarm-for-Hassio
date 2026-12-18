[![hacs_badge](https://img.shields.io/badge/HACS-Default-orange.svg?style=for-the-badge)](https://github.com/custom-components/hacs)
<br><a href="https://www.buymeacoffee.com/4nd3rs" target="_blank"><img src="https://cdn.buymeacoffee.com/buttons/default-black.png" width="150px" height="35px" alt="Buy Me A Coffee" style="height: 35px !important;width: 150px !important;" ></a>

## Visonic/Bentel/Tyco Alarm Sensor
This component interfaces with the API server hosted by your home alarm system company.

It is dependant on the Python module: https://github.com/And3rsL/VisonicAlarm2 which will automatically be installed when running the sensor component. This library has much more functionality than this component utilises, so feel free to check it out of you are into Python 3 programming.

This is unsupported by Visonic - they don't publish their REST API. It is also unsupported by me. I accept no liability for your use of the component or library nor for any loss or damage resulting from security breaches at your property.

### Introduction
This component creates one **alarm panel** device that shows the state of the alarm system and lets you arm and disarm it. Every door/window contact and motion detector gets its own device under it:

- **Contacts** are binary sensors that are on when the door or window is open.
- **Motion detectors** have an **Armed** binary sensor that is on when their zone is armed. The API does not report motion itself.

It polls the API server every 10 seconds, which is the same interval as the app does its updates. So there is up to a 10 second delay between updates.

### Requirements
The component has only been tested with a Visonic PowerMaster 10 with a PowerLink 3 ethernet module, so it might not work with (but should) other Visonic alarm systems.

### Configuration
Go to **Settings > Devices & services > Add integration** and pick **Visonic/Bentel/Tyco Alarm System**.

The **server**, **panel ID**, **user code**, **email** and **password** are the same ones you use in the Visonic-GO/BW app. The user must be the MASTER USER, and the panel must already be added to the account. The **app ID** is any UUID; a new one is filled in for you.

Under **Configure** you can choose whether a code is needed to arm or disarm, and shift event log times by a number of hours.

#### Upgrading from YAML
An existing `visonicalarm:` YAML configuration is imported automatically on the first start, and the alarm panel keeps its entity id. Then remove it from `configuration.yaml`. The old `sensor.*` contact entities are replaced by `binary_sensor.*` entities, so update automations that use them and delete the old ones.

### Screenshots ###
![Alarm Panel dialog](https://github.com/And3rsL/VisonicAlarm-for-Hassio/blob/master/HomeAssistantArmDialog2.png)
