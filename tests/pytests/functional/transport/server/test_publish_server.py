import asyncio

import salt.transport


async def test_publsh_server(
    io_loop, minion_opts, master_opts, transport, process_manager
):
    minion_opts["transport"] = master_opts["transport"] = transport

    pub_server = salt.transport.publish_server(master_opts)
    pub_server.pre_fork(process_manager)
    await asyncio.sleep(3)

    pub_client = salt.transport.publish_client(
        minion_opts, io_loop, master_opts["interface"], master_opts["publish_port"]
    )
    await pub_client.connect()

    # Yield to loop in order to allow pub client to connect.
    event = asyncio.Event()

    messages = []

    async def handle_msg(msg):
        messages.append(msg)
        event.set()

    try:
        pub_client.on_recv(handle_msg)
        # TODO: Fix this inconsistancy.
        if transport == "zeromq":
            msg = b"meh"
        else:
            msg = {b"foo": b"bar"}
        # PUB/SUB drops what is published before the subscription reaches
        # the publisher, which on a loaded host can take longer than the
        # sleep above. Publish until the message gets through.
        loop = asyncio.get_running_loop()
        deadline = loop.time() + 30
        while not event.is_set():
            assert loop.time() < deadline, "Published message never received"
            await pub_server.publish(msg)
            try:
                await asyncio.wait_for(event.wait(), 1)
            except asyncio.TimeoutError:
                pass
        assert messages
        assert all(received == msg for received in messages)
    finally:
        pub_server.close()
        pub_client.close()

    # Yield to loop in order to allow background close methods to finish.
    await asyncio.sleep(0.3)
