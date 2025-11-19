"""
Database Connection Manager
File: db_connection.py
COMPLETE & ERROR-FREE VERSION

Singleton pattern for managing MySQL connection with robust error handling.
Provides:
 - execute_query(query, params, fetch_one=False)
 - execute_update(query, params)
 - execute_procedure(proc_name, params)
 - get_last_insert_id()
 - test_connection()
"""

import mysql.connector
from mysql.connector import Error
import sys
import time

# Try to import DB config from config.py
try:
    from config import DB_CONFIG, DEBUG
except ImportError:
    print("❌ Error: config.py not found!")
    print("   Make sure config.py is in the same directory and defines DB_CONFIG and DEBUG")
    sys.exit(1)


class DatabaseConnection:
    """Singleton database connection manager with comprehensive error handling"""

    _instance = None
    _connection = None

    def __new__(cls):
        """Ensure only one instance exists (Singleton pattern)"""
        if cls._instance is None:
            cls._instance = super(DatabaseConnection, cls).__new__(cls)
        return cls._instance

    def connect(self):
        """
        Establish database connection with error handling

        Returns:
            mysql.connector.connection.MySQLConnection: Database connection

        Raises:
            Exception: If connection fails
        """
        try:
            # Check if connection exists and is still valid
            if self._connection is None or not getattr(self._connection, "is_connected", lambda: False)():
                if DEBUG:
                    print("[DB] Attempting to connect to database...")
                self._connection = mysql.connector.connect(**DB_CONFIG)

                if DEBUG:
                    print("=" * 60)
                    print("✅ DATABASE CONNECTED SUCCESSFULLY!")
                    print("=" * 60)
                    print(f"   Host: {DB_CONFIG.get('host')}")
                    print(f"   Database: {DB_CONFIG.get('database')}")
                    print(f"   User: {DB_CONFIG.get('user')}")
                    print("=" * 60)

            return self._connection

        except Error as err:
            # small retry attempt
            time.sleep(0.25)
            try:
                self._connection = mysql.connector.connect(**DB_CONFIG)
                return self._connection
            except Error:
                error_msg = f"Database connection failed: {err}"

                if DEBUG:
                    print("\n" + "=" * 60)
                    print("❌ DATABASE CONNECTION ERROR")
                    print("=" * 60)
                    print(f"Error: {err}")
                    print(f"Error Code: {getattr(err, 'errno', 'N/A')}")
                    print(f"SQL State: {getattr(err, 'sqlstate', 'N/A')}")
                    print("\nConfiguration used:")
                    safe_config = DB_CONFIG.copy()
                    safe_config['password'] = '****' if DB_CONFIG.get('password') else 'NOT SET'
                    for key, value in safe_config.items():
                        print(f"   {key}: {value}")
                    print("=" * 60)
                    print("\nTroubleshooting:")
                    print("1. Check if MySQL server is running")
                    print("2. Verify password in config.py")
                    print("3. Ensure database exists")
                    print("4. Check MySQL user permissions")
                    print("=" * 60 + "\n")

                raise Exception(error_msg)

    def get_cursor(self, dictionary=True):
        """
        Get database cursor

        Args:
            dictionary (bool): If True, returns rows as dictionaries

        Returns:
            mysql.connector.cursor: Database cursor
        """
        conn = self.connect()
        return conn.cursor(dictionary=dictionary)

    def execute_query(self, query, params=None, fetch_one=False):
        """
        Execute SELECT query

        Args:
            query (str): SQL query string
            params (tuple): Query parameters
            fetch_one (bool): If True, returns single row

        Returns:
            list or dict: Query results
        """
        cursor = self.get_cursor()
        try:
            if DEBUG:
                truncated = (query[:200] + '...') if len(query) > 200 else query
                print(f"\n[DEBUG] Executing query: {truncated}")
                if params:
                    print(f"[DEBUG] With params: {params}")

            cursor.execute(query, params or ())

            if fetch_one:
                result = cursor.fetchone()
            else:
                result = cursor.fetchall()

            if DEBUG:
                result_count = 1 if fetch_one else (len(result) if result else 0)
                print(f"[DEBUG] Query returned {result_count} row(s)")

            return result

        except Error as err:
            error_msg = f"Query execution failed: {err}"

            if DEBUG:
                print("\n" + "=" * 60)
                print("❌ QUERY EXECUTION ERROR")
                print("=" * 60)
                print(f"Error: {err}")
                print(f"Query: {query}")
                print(f"Params: {params}")
                print("=" * 60 + "\n")

            raise Exception(error_msg)

        finally:
            try:
                cursor.close()
            except Exception:
                pass

    def execute_update(self, query, params=None):
        """
        Execute INSERT/UPDATE/DELETE query

        Args:
            query (str): SQL query string
            params (tuple): Query parameters

        Returns:
            int: Number of affected rows
        """
        cursor = self.get_cursor()
        try:
            if DEBUG:
                truncated = (query[:200] + '...') if len(query) > 200 else query
                print(f"\n[DEBUG] Executing update: {truncated}")
                if params:
                    print(f"[DEBUG] With params: {params}")

            cursor.execute(query, params or ())
            self.connect().commit()

            rowcount = cursor.rowcount

            if DEBUG:
                print(f"[DEBUG] Affected rows: {rowcount}")

            return rowcount

        except Error as err:
            try:
                self.connect().rollback()
            except Exception:
                pass
            error_msg = f"Update execution failed: {err}"

            if DEBUG:
                print("\n" + "=" * 60)
                print("❌ UPDATE EXECUTION ERROR")
                print("=" * 60)
                print(f"Error: {err}")
                print(f"Query: {query}")
                print(f"Params: {params}")
                print("=" * 60 + "\n")

            raise Exception(error_msg)

        finally:
            try:
                cursor.close()
            except Exception:
                pass

    def execute_procedure(self, proc_name, params=None):
        """
        Execute stored procedure

        Args:
            proc_name (str): Procedure name
            params (list): List of parameters including OUT parameters

        Returns:
            dict: Dictionary with 'results' (result sets) and 'out_params' (OUT parameter values)
        """
        cursor = self.get_cursor()
        try:
            if DEBUG:
                print(f"\n[DEBUG] Calling procedure: {proc_name}")
                print(f"[DEBUG] With params: {params}")

            # Call procedure and get argument list returned by callproc (OUT params included)
            result_args = cursor.callproc(proc_name, params or [])

            # Fetch all stored result sets
            results = []
            try:
                for result_set in cursor.stored_results():
                    results.append(result_set.fetchall())
            except Exception:
                # some procedures may not produce stored_results
                pass

            # Commit transaction if procedure made changes
            try:
                self.connect().commit()
            except Exception:
                pass

            if DEBUG:
                print(f"[DEBUG] Procedure returned {len(results)} result set(s)")
                print(f"[DEBUG] OUT parameters: {result_args}")

            return {
                'results': results,
                'out_params': tuple(result_args) if result_args is not None else ()
            }

        except Error as err:
            try:
                self.connect().rollback()
            except Exception:
                pass
            error_msg = f"Procedure execution failed: {err}"

            if DEBUG:
                print("\n" + "=" * 60)
                print("❌ PROCEDURE EXECUTION ERROR")
                print("=" * 60)
                print(f"Error: {err}")
                print(f"Procedure: {proc_name}")
                print(f"Params: {params}")
                print("=" * 60 + "\n")

            raise Exception(error_msg)

        finally:
            try:
                cursor.close()
            except Exception:
                pass

    def get_last_insert_id(self):
        """
        Get last inserted auto-increment ID

        Returns:
            int: Last insert ID
        """
        cursor = self.get_cursor()
        try:
            cursor.execute("SELECT LAST_INSERT_ID() as id")
            result = cursor.fetchone()
            return result['id'] if result else None
        finally:
            try:
                cursor.close()
            except Exception:
                pass

    def test_connection(self):
        """
        Test database connection and return comprehensive diagnostics

        Returns:
            dict: Diagnostics information including table/function/procedure/trigger counts
        """
        try:
            conn = self.connect()
            cursor = conn.cursor(dictionary=True)

            # Get MySQL version and current database (safe alias 'db_name' used)
            cursor.execute("SELECT VERSION() as version, DATABASE() as db_name")
            result = cursor.fetchone()

            # Count tables
            cursor.execute("SHOW TABLES")
            tables = cursor.fetchall()

            # Count functions
            cursor.execute(
                "SELECT COUNT(*) as count FROM information_schema.ROUTINES "
                "WHERE ROUTINE_SCHEMA = %s AND ROUTINE_TYPE = 'FUNCTION'",
                (DB_CONFIG['database'],)
            )
            functions_count = cursor.fetchone()['count']

            # Count procedures
            cursor.execute(
                "SELECT COUNT(*) as count FROM information_schema.ROUTINES "
                "WHERE ROUTINE_SCHEMA = %s AND ROUTINE_TYPE = 'PROCEDURE'",
                (DB_CONFIG['database'],)
            )
            procedures_count = cursor.fetchone()['count']

            # Count triggers
            cursor.execute(
                "SELECT COUNT(*) as count FROM information_schema.TRIGGERS "
                "WHERE TRIGGER_SCHEMA = %s",
                (DB_CONFIG['database'],)
            )
            triggers_count = cursor.fetchone()['count']

            cursor.close()

            diagnostics = {
                'status': 'Connected',
                'version': result.get('version') if result else None,
                'database': result.get('db_name') if result else None,
                'tables': len(tables),
                'functions': functions_count,
                'procedures': procedures_count,
                'triggers': triggers_count
            }

            # Print diagnostics
            if DEBUG:
                print("\n" + "=" * 60)
                print("📊 DATABASE DIAGNOSTICS")
                print("=" * 60)
                print(f"Status: {diagnostics['status']}")
                print(f"MySQL Version: {diagnostics['version']}")
                print(f"Database: {diagnostics['database']}")
                print(f"Tables: {diagnostics['tables']}")
                print(f"Functions: {diagnostics['functions']}")
                print(f"Procedures: {diagnostics['procedures']}")
                print(f"Triggers: {diagnostics['triggers']}")
                print("=" * 60)

            return diagnostics

        except Exception as e:
            return {
                'status': 'Error',
                'error': str(e)
            }

    def close(self):
        """Close database connection"""
        if self._connection and getattr(self._connection, "is_connected", lambda: False)():
            try:
                self._connection.close()
                if DEBUG:
                    print("🔌 Database connection closed")
            except Exception:
                pass


# Convenience functions for easy access
def get_db():
    """
    Get database instance

    Returns:
        DatabaseConnection: Database connection instance
    """
    return DatabaseConnection()


def test_db_connection():
    """
    Test database connection

    Returns:
        dict: Diagnostics information
    """
    db = get_db()
    return db.test_connection()


# Test the connection when this file is run directly
if __name__ == "__main__":
    print("=" * 60)
    print("🧪 TESTING DATABASE CONNECTION")
    print("=" * 60 + "\n")

    try:
        diagnostics = test_db_connection()

        if diagnostics.get('status') == 'Connected':
            print("\n" + "=" * 60)
            print("✅ DATABASE CONNECTION SUCCESSFUL!")
            print("=" * 60)
            print(f"Database: {diagnostics.get('database')}")
            print(f"Tables: {diagnostics.get('tables')}")
            print(f"Functions: {diagnostics.get('functions')}")
            print(f"Procedures: {diagnostics.get('procedures')}")
            print(f"Triggers: {diagnostics.get('triggers')}")
            print("=" * 60 + "\n")

            print("✅ All systems ready! You can now run main.py")
            sys.exit(0)
        else:
            print("\n" + "=" * 60)
            print("❌ DATABASE CONNECTION FAILED!")
            print("=" * 60)
            print(f"Error: {diagnostics.get('error', 'Unknown error')}")
            print("=" * 60 + "\n")

            print("Please check:")
            print("1. MySQL server is running")
            print("2. Password in config.py is correct")
            print("3. Database exists")
            print("4. User has proper permissions")
            sys.exit(1)

    except Exception as e:
        print("\n" + "=" * 60)
        print("❌ CRITICAL ERROR!")
        print("=" * 60)
        print(f"Error: {str(e)}")
        print("=" * 60 + "\n")
        sys.exit(1)
