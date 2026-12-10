import logging
import socket
from abc import ABC, abstractmethod
from configparser import ConfigParser

from kieker.monitoring.util import TimeStamp
from kieker.monitoring.writer_controller import WriterController
from kieker.common.record.misc.KiekerMetadataRecord import KiekerMetadataRecord
from kieker.monitoring.util import VERSION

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

    def __init__(self, config=None):
        if config is None:
            return
        if self.is_monitoring_enabled():
            self.enable_monitoring()

    def new_monitoring_record(self, record):
        ''' Delegates a record to a write_ctrl'''
        # This method is the same as
        # MonitoringController.__inst.write_ctrl.new_monitoring_record
        return self.write_ctrl.new_monitoring_record(record)

    def is_monitoring_enabled(self):
        return self.get_instance().state_ctrl.is_monitoring_enabled()

    def enable_monitoring(self):
        return self.new_monitoring_record(
                KiekerMetadataRecord(
                    VERSION,
                    self.get_name(),
                    self.get_hostname(),
                    1,  # experiment_id
                    False,  # debug_mode
                    0,  # time_offset
                    'NANOSECONDS',  # time_unit
                    0  # number_of_records
                    )
                )

        #return self.get_instance().state_ctrl.enable_monitoring()

    @classmethod
    def get_instance(cls):
        return cls.__inst

    def get_name(self):
        self.get_instance().state_ctrl.get_name()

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

        config_parser = ConfigParser()
        config_parser.read(config)
        self.name = config_parser.get('General', 'controller_name')
        self.monitoring_enabled = config_parser.get('General', 'kieker.monitoring.enabled')
        hostname_tmp = '<UNKNOWN>'
        try:
            hostname_tmp = socket.gethostname()
        except OSError as e:
            self.logger.info('Failed to retrieve hostname', e)
        self.hostname = hostname_tmp

    def get_name(self):
        return self.name

    def is_monitoring_enabled(self):
        return self.monitoring_enabled

    def enable_monitoring(self):
        # state_listener.before_enable_monitoring()
        return True

    def get_hostname(self):
        return self.hostname

    def initialize(self):
        pass

    def cleanup(self):
        pass

    def toString(self):
        pass
