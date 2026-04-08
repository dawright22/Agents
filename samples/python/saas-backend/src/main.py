# Copyright (c) Microsoft Corporation. All rights reserved.
# Licensed under the MIT License.

import asyncio
import logging

ms_agents_logger = logging.getLogger("microsoft_agents")
ms_agents_logger.addHandler(logging.StreamHandler())
ms_agents_logger.setLevel(logging.INFO)

from .agent import AGENT_APP, CONNECTION_MANAGER, _poll_saas_backend
from .start_server import start_server

# Start the background polling loop before the server begins accepting requests.
loop = asyncio.new_event_loop()
asyncio.set_event_loop(loop)
loop.create_task(_poll_saas_backend())

start_server(
    agent_application=AGENT_APP,
    auth_configuration=CONNECTION_MANAGER.get_default_connection_configuration(),
)
