
import logging

from pymongo import monitoring, MongoClient
from typing import List, Dict, Any, Literal
from dotenv import load_dotenv
from os import getenv, listdir

LOG_FORMAT = '[%(levelname)s] %(asctime)s: > %(module)s > %(funcName)s > %(lineno)d: %(message)s'

class SimpleMongoException(Exception):
    def __init__(self, message):
        self.message = message
        super().__init__(self.message)

class SimpleMongoConfig():
    def __init__(self):
        if ('.env' in listdir()):
            load_dotenv(override = True)

        self.uri = getenv('mongo.uri', 'mongodb+srv://localhost:27017')
        self.database = getenv('mongo.database', None)
        self.connect = True
        self.timeout = getenv('mongo.timeout', 30000) # default None
        self.connect_timeout = getenv('mongo.connect.timeout', 20000)
        self.socket_timeout = getenv('mongo.socket.timeout.ms', 30000) # default None
        self.min_pool_size = getenv('mongo.max.pool.size', 0)
        self.max_pool_size = getenv('mongo.min.pool.size', 100)
        self.max_connecting = getenv('mongo.max.connecting', 1) # default 2
        self.debug_command = self.__parse_boolean(getenv('mongo.debug.command.active', 'false'))
        
        if self.debug_command:
            logging.basicConfig(
                level=logging.DEBUG,
                format = LOG_FORMAT
            )
        else: 
            logging.basicConfig(
                level=logging.INFO,
                format = LOG_FORMAT
            )
    
    def __parse_boolean(self, b: str):
        match b: 
            case 'true': 
                return True
            case 'false':
                return False
            case _:
                raise SimpleMongoException('mongo.debug.command.active is invalid.')


    def __str__(self):
        return f'''Configs: [
        database: {self.database},
        timeout: {self.timeout},
        connect.timeout: {self.connect_timeout},
        socket.timeout: {self.socket_timeout},
        min.pool.size: {self.min_pool_size},
        max.pool.size: {self.max_pool_size},
        max.connecting: {self.max_connecting},
        debug.command.active: {self.debug_command}
    ]'''


class CommandLogger(monitoring.CommandListener):
    def __init__(self):
        monitoring.register(self)

    def started(self, event):
        logging.debug('Command {0.command_name} with request id '
                     '{0.request_id} started on server '
                     '{0.connection_id}'.format(event))

    def succeeded(self, event):
        logging.debug('Command {0.command_name} with request id '
                     '{0.request_id} on server {0.connection_id} '
                     'succeeded in {0.duration_micros} '
                     'microseconds'.format(event))

    def failed(self, event):
        logging.debug('Command {0.command_name} with request id '
                     '{0.request_id} on server {0.connection_id} '
                     'failed in {0.duration_micros} '
                     'microseconds'.format(event))

class Documents():
    def __init__(self, collection: str, data: List|Dict|List[Dict]|List[Dict[str, Any]]|List[Dict[Any, Any]]) -> None:
        self.collection = collection
        self.data = data
        self.size = len(data)
        self.preview = {}
        self.schema = {}

        if self.size > 0:
            self.preview = self.data[0]
            self.schema = {k: self.__get_type(v) for k, v in self.preview.items()}

    def __get_type(self, object: Any):
        types = {
            str: 'str',
            int: 'int',
            bytes: 'bytes',
            bytearray: 'array bytes',
            complex: 'complex',
            tuple: 'tuple',
            bool: 'boolean',
            float: 'float',
            list: 'list',
            dict: 'dict'
        }
        return types.get(type(object), 'object')

    def __str__(self):
        return f'{self.collection}: [ size: {self.size}, schema: {self.schema} ]'


class SimpleMongoClient(MongoClient):
    def __init__(self, database: str = None):
        self.configs = SimpleMongoConfig()
        self.database = database

        super().__init__(
            host = self.configs.uri,
            connect = self.configs.connect,
            timeoutMS = self.configs.timeout,
			connectTimeoutMS = self.configs.connect_timeout,
            socketTimeoutMS = self.configs.socket_timeout,
            maxPoolSize = self.configs.max_pool_size,
            minPoolSize = self.configs.min_pool_size,
            maxConnecting = self.configs.max_connecting,
            event_listeners = [CommandLogger()]
        )

        if not self.database:
            self.database = self.configs.database
        else:
            self.configs.database = self.database

        if self.database is None:
            raise SimpleMongoException('mongo.database not found.')

        if self.is_primary:
            logging.info(f'Client conectado com sucesso ao Mongo DB {self.primary}')

        if self.configs.debug_command:
            logging.debug(self.configs)

        self.db = self.get_database(self.database)

    def add(self, documents: Documents) -> None:
        self.db.get_collection(documents.collection).insert_many(documents.data, ordered = False)

    def get(self, collection: str, **args) -> Documents:
        documents = list(self.db.get_collection(collection).find(args, {'_id': False}))
        return Documents(collection, documents)

    def update(self, 
               collection: str,
               query_condition: Dict[str, Any]|Dict[str, Dict]|Dict[Any, Any],
               new: Dict[str, Any]|Dict[Any, Any], 
               operation: Literal['$inc', '$set', '$push', '$unset'] = '$set'
        ) -> None:
        self.db.get_collection(collection).update_many(query_condition, {operation: new})

    def delete(self, collection: str, **args) -> None:
        self.db.get_collection(collection).delete_many(args)

