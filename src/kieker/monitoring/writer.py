
import errno
import os
import socket as s
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path
from configparser import ConfigParser
from struct import pack

from kieker.monitoring.fileregistry import WriterRegistry
from kieker.monitoring.serialization import BinarySerializer, Serializer
from kieker.monitoring.util import TimeStamp, get_prefix, FILE_PREFIX, MAP_FILENAME


class DummyWriter:
    ''' This writer, is used to simulate writing, no records are written '''

    def __init__(self):
        pass

    def on_new_registry_entry(self, value, idee):
        pass

    def writeMonitoringRecord(self, record):
        pass

    def _serialize(self, record, idee):
        pass

    def onStarting(self):
        pass

    def on_terminating(self):
        pass

    def to_string(self):
        pass


class FileWriter:
    ''' This writer, is used to write the records directly into local files '''

    def __init__(self, config, string_buffer):
        config_parser = ConfigParser()
        config_parser.read(config)
        log_folder = self.build_kieker_log_folder(config)
        self.log_folder_name = str(log_folder)
        try:
            log_folder.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            raise RuntimeError("Error on creating Kieker's log directory.", e)
        self.counter = 0  # RotatingLogFilePoolHandler.java
        self.file_extension_with_dot = '.dat'
        self.file_path = f"{self.log_folder_name}/{self.request_file()}"
        self.string_buffer = string_buffer
        self.serializer = Serializer(self.string_buffer)
        self.writer_registry = WriterRegistry(self)
        self.map_file_writer = MappingFileWriter(log_folder)
        self.auto_set_logging_timestamp = False

    def on_new_registry_entry(self, value, idee):
        self.map_file_writer.add(value, idee)

    def request_file(self):
        now = datetime.now(timezone.utc)
        timestamp = now.strftime('%Y%m%d-%H%M%S') + f"{now.microsecond // 1000:03d}"
        file_name = f"{FILE_PREFIX}-{timestamp}-UTC-{self.counter:03d}{self.file_extension_with_dot}"
        return file_name

    def build_kieker_log_folder(self, config):

        utc_now = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        current_date_str = f'{utc_now}-{time.get_time()}'

        config_parser = ConfigParser()
        config_parser.read(config)
        host_name = config_parser.get('General', 'host_name')
        controller_name = config_parser.get('General', 'controller_name')
        custom_storage_path = config_parser.get('FileWriter', 'custom_storage_path')

        filename = f"{FILE_PREFIX}-{current_date_str}-UTC-{host_name}-{controller_name}"

        return Path(custom_storage_path) / filename

    def writeMonitoringRecord(self, record):
        __module = record.__class__.__module__
        __qualname = record.__class__.__qualname__
        record_class_name = __module + '.' + __qualname
        #self.writer_registry.register(record_class_name)
        self.writer_registry.register(__module)
        self._serialize(record, self.writer_registry.get_id(__module))

    def _serialize(self, record, idee):
        # fetch record line
        header = f'${idee};'
        self.string_buffer.append(header)
        self.serializer.put_long(time.get_time())
        record.serialize(self.serializer)
        write_string = ''.join(map(str, self.string_buffer)) + '\n'
        # clear buffer
        self.string_buffer.clear()
        # write to the file
        with open(self.file_path, 'a') as file:
            file.write(write_string)
            file.close()

    def onStarting(self):
        pass

    def on_terminating(self):
        pass

    def to_string(self):
        pass


class MappingFileWriter:

    def __init__(self, log_folder):
        self.map_file_path = f'{log_folder}/{MAP_FILENAME}'

    def add(self, class_name, Id):
        with open(self.map_file_path, 'a') as file:
            write_string = f'${Id}={class_name}\n'
            file.write(write_string)
            file.close()


lock = threading.Lock()

time = TimeStamp()


class TCPWriter:
    ''' Sends the record data to a remote data collector. '''

    def __init__(self, config):
        config_parser = ConfigParser()
        config_parser.read(config)
        self.socket = s.socket(s.AF_INET, s.SOCK_STREAM)
        # !!enable multiconnection on the collector and sender!!
        self.multConnections = config_parser.getboolean(
            'General', 'multiple_Connections')
        self.host = config_parser.get('Tcp', 'host')
        self.port = config_parser.getint('Tcp', 'port')
        self.connetction_timeout = config_parser.getint(
            'Tcp', 'connection_timeout')
        self.max_retries = 1000000
        if not self.multConnections:
            for attempt in range(1, self.max_retries + 1):
                ret = self.socket.connect_ex((self.host, self.port))
                if ret == 0:
                    break
                elif ret == errno.ECONNREFUSED:
                    continue
                else:
                    print(f"Connection failed with {os.strerror(ret)}. Aborting.")
                    break
        self.writer_registry = WriterRegistry(self)
        self.serializer = BinarySerializer([], self.writer_registry)

    def on_new_registry_entry(self, value, idee):
        # int - id, int-length, bytesequences
        # encode value in utf-8 and pack it with the id
        # value should be always a string
        v_encode = str(value).encode('utf-8')
        format_string = f'!iii{len(v_encode)}s'
        result = pack(format_string, -1, idee, len(v_encode), v_encode)
        try:
            if self.multConnections:
                self.socket.connect_ex((self.host, self.port))
                self.socket.sendall(result)
                self.socket.close()
            else:
                self.socket.sendall(result)
        except OSError as e:
            print(repr(e))  # TODO: better exception handling

    def writeMonitoringRecord(self, record):
        # fetch record name
        lock.acquire()
        record_class_name = record.__class__.__name__
        prefix = get_prefix(record_class_name)
        record_class_name = prefix + record_class_name
        # register class name and append it to the sent record
        self.writer_registry.register(record_class_name)
        self.serializer.put_string(record_class_name)
        self.serializer.put_long(time.get_time())
        # send record
        record.serialize(self.serializer)
        binarized_record = self.serializer.pack()
        lock.release()
        # try to send
        try:
            if self.multConnections:
                self.socket.connect_ex((self.host, self.port))
                self.socket.sendall(binarized_record)
                self.socket.close()
            else:
                self.socket.sendall(binarized_record)
        except OSError as e:
            # TODO: Better exception handling for tcp
            print(repr(e))

    def on_terminating(self):
        # TODO
        pass
