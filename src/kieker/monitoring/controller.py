import logging
import socket
from abc import ABC, abstractmethod

from kieker.monitoring.util import TimeStamp
from kieker.monitoring.writer_controller import WriterController

# I think that calss can/should be removed. But in the future we might
# have more complex MonitoringController


class AbstractController(ABC):

    def __init__(self, domain, tcp_enabled, reader_thread, port, terminated):
        self.domain = domain
        self.tcp_enabled = tcp_enabled
        self.reader_thread = reader_thread
        self.port = port
        self.terminated = terminated
        self.logger = logging.getLogger('ControllerLogger')
        self.threading = None

    @abstractmethod
    def initialize(self):
        if self.tcp_enabled is True:
            self.logger.info('Start Thread reader')
            self.threading.start()

    @abstractmethod
    def cleanup(self):
        if self.tcp_enabled:
            self.logger.info('Terminate')

    @abstractmethod
    def toString(self):
        pass


class MonitoringController:
    ''' This class controlls the monitoring process. Only one instance of this
    class can exist at one time. '''
    __inst = None  # instance

    def __new__(cls, config=None):
        if MonitoringController.__inst is None:
            MonitoringController.__inst = object.__new__(cls)
        if config is not None:
            MonitoringController.__inst.write_ctrl = WriterController(
                config)
            MonitoringController.__inst.timesource_ctrl = TimeSourceController(
                TimeStamp())
            MonitoringController.__inst.state_ctrl = StateController(config)
        return MonitoringController.__inst

    def new_monitoring_record(self, record):
        ''' Delegates a record to a write_ctrl'''
        # This method is the same as
        # MonitoringController.__inst.write_ctrl.new_monitoring_record
        return self.write_ctrl.new_monitoring_record(record)

    @classmethod
    def get_instance(cls):
        return cls.__inst

    def get_hostname(self):
        self.get_instance().state_ctrl.get_hostname()


# This class can/should be removed since it does not provide something
# which cannot be achieved without it
class TimeSourceController(AbstractController):

    def __init__(self, time_source):

        self.time_source = time_source

    def initialize(self):
        pass

    def cleanup(self):
        pass

    def toString(self):
        pass

    def get_time(self):
        return self.time_source.get_time()

class StateController(AbstractController):

    def __init__(self, config=None):
        self.logger = logging.getLogger(f'{self.__class__.__module__}.{self.__class__.__qualname__}')
        hostname_tmp = '<UNKNOWN>'
        try:
            hostname_tmp = socket.gethostname()
        except OSError as e:
            self.logger.info('Failed to retrieve hostname', e)
        self.hostname = hostname_tmp

    def get_hostname(self):
        return self.hostname

    def initialize(self):
        pass

    def cleanup(self):
        pass

    def toString(self):
        pass
