#==============================================================================
# Siqo class IMarkov
#------------------------------------------------------------------------------
import math
import random  as rnd

from   .                      import logger
from   .idata                 import InfoData

#==============================================================================
# Module's constants
#------------------------------------------------------------------------------
_VER    = '1.2.2'
_IND    = '|  '                        # Info indentation

_IPTYPE_MARKOV = 'ipMarkovGen'

_AXES = {"x"   : "Value"}

_VALS = {"obs" : {'name': "Observations",    "color": '#9467bd'}
        ,"loc" : {'name': "Local prob",      "color": '#2ca02c'}
        ,"pro" : {'name': "Joint prob",      "color": '#1f77b4'}
        ,"dis" : {'name': "Discrimination",  "color": '#ff7f0e'}
        ,"for" : {'name': "Force",           "color": '#d62728'}
        ,"mrk" : {'name': "Markov analyser", "color": '#9467bd'}
        }

_DIM_MAX      =  10  # Maximum allowed dimension for the Markov process
_DIM_NEXT_OBS =   5  # Minimum observations as count of values needed for creating next dimension
_DIM_NEXT_DIS = 0.2  # Minimum discrimination needed for next dimension creation

#==============================================================================
# Module's variables
#------------------------------------------------------------------------------
InfoData.setSchema(_IPTYPE_MARKOV, {"axes": _AXES, "vals": _VALS})

#==============================================================================
# IMarkov
#------------------------------------------------------------------------------
class IMarkov(InfoData):

    #==========================================================================
    # Static variables & methods
    #--------------------------------------------------------------------------
    _INFO_STRUCT    = True
    _INFO_HISTOGRAM = False

    #==========================================================================
    # Constructor & utilities
    #--------------------------------------------------------------------------
    def __init__(self, name, register=True):
        "Calls constructor of IMarkov process analyser/generator"

        logger.debug(f"{name}.constructor: Creating IMarkov object")

        #----------------------------------------------------------------------
        # Super constructor
        #----------------------------------------------------------------------
        super().__init__(name, register=register)
        self.setIpType(_IPTYPE_MARKOV)

        #----------------------------------------------------------------------
        # IMarkov specific parameters
        #----------------------------------------------------------------------
        self.param['dis_min'] = {'label': 'Minimálna diskriminácia', 'value': _DIM_NEXT_DIS, 'type': 'real'}  # Minimum discrimitaion needed for the next dimension creation

        #----------------------------------------------------------------------
        # Private datove polozky triedy
        #----------------------------------------------------------------------
        self.totObs   = 0     # Total number of observations in this Markov object
        self.mrkPro   = 1     # Probability associated with this Markov analyser, updated during computation
        self.eqProb   = 1     # Equal probability for all points, eqProb = 1 / len(self.points) if len(self.points) > 0 else 0

        #----------------------------------------------------------------------
        # Dynamic variables of the Markov process, used to store the last dim observed values
        #----------------------------------------------------------------------
        self.obsVals     = []     # List of potentialy observed values for this Markov process, max length = _DIM_MAX
        self.actPoint    = None   # Active InfoPoint in this Markov object
        self.needCompute = False  # Flag if probabilities and gains need to be recomputed

        #----------------------------------------------------------------------
        # Inicializujem histogram, na zaciatku neobsahuje ziadne body, preto cnts=(0,)
        #----------------------------------------------------------------------
        self.init( cnts=(0,) )

        #----------------------------------------------------------------------
        logger.debug(f"{self.param['name']['value']}.constructor: done")

    #--------------------------------------------------------------------------
    def getCreateParams(self)->list:
        """Returns list of params to be asked from the user during create dialogue.
        """

        return ['dis_min']

    #--------------------------------------------------------------------------
    def useCreateParams(self):
        """Use the class-specific parameters obtained during the creation of the InfoData.
        """

        pass

    #--------------------------------------------------------------------------
    def reset(self):
        """Resets the Markov analyser to its initial state.
        """

        logger.debug(f"{self.param['name']['value']}.reset: Resetting Markov analyser")

        #----------------------------------------------------------------------
        # Reset total observations and active point
        #----------------------------------------------------------------------
        self.init( cnts=(0,) )
        self.mrkPro      = 1
        self.totObs      = 0
        self.eqProb      = 1

        self.obsVals     = []
        self.actPoint    = None
        self.needCompute = False

        #----------------------------------------------------------------------
        logger.info(f"{self.param['name']['value']}.reset: Markov analyser reset complete")

    #--------------------------------------------------------------------------
    def setNamePro(self, mrkPro):
        """Name of Markov analyser has format 'Markov/(7)/(3){mrkPro}.
        This method sets the probability associated with this Markov analyser.
        """
        #----------------------------------------------------------------------
        # Odstranim z name {mrkPro} ak existuje
        #----------------------------------------------------------------------
        if '{' in self.param['name']['value'] and '}' in self.param['name']['value']:
            self.param['name']['value'] = self.param['name']['value'][:self.param['name']['value'].rfind('{')]

        #----------------------------------------------------------------------
        # Doplnim do name aktualnu hodnotu {mrkPro}
        #----------------------------------------------------------------------
        self.param['name']['value'] += f"{{{mrkPro:6.4f}}}"

    #--------------------------------------------------------------------------
    def __str__(self):
        """Return all info message lines joined with a newline after each line.
        """
        return ''.join(f'{msg}\n' for msg in self.info()['msg'])

    #--------------------------------------------------------------------------
    def info(self, indent=0, full=False) -> dict:
        """Create information about this Markov analyser.

           If `full` is True, include information about all points and nested
           Markov analysers. Return a dictionary with 'res', 'dat', and 'msg'
           keys; 'msg' is a list of individual message lines without trailing
           newline characters.
        """

        logger.debug(f"{self.param['name']['value']}.info: full={full}")
        dat = {}
        msg = []
        if indent == 0: msg = [f"{indent*_IND}{60*'='}"]


        struct    = self._INFO_STRUCT
        histogram = True if full else False

        #----------------------------------------------------------------------
        # Recompute probabilities and gains if needed
        #----------------------------------------------------------------------
        if self.needCompute: self._compute()

        #----------------------------------------------------------------------
        # Info o strukture
        #----------------------------------------------------------------------
        if struct:
            dat['ver'           ] = _VER
            dat['axeName'       ] = self.axeNameByKey('x')
            dat['idType'        ] = self.param['idType' ]['value']
            dat['ipType'        ] = self.param['ipType' ]['value']
            dat['dis_min'       ] = self.param['dis_min']['value']
            dat['mrkPro'        ] = self.mrkPro
            dat['totObs'        ] = self.totObs
            dat['eqProb'        ] = self.eqProb
            dat['actVals'       ] = self.obsVals

            #------------------------------------------------------------------
            # Add each structural field as a separate message line.
            #------------------------------------------------------------------
            for key, val in dat.items():
                msg.append(f"{indent*_IND}{key:<15}: {val}")

            #------------------------------------------------------------------
            # Active Points
            #------------------------------------------------------------------
            msg.append(f"{indent*_IND}")
            msg.append(f"{indent*_IND}Active Points")

            for actPt in self.actPoints():

                posStr = actPt._posStr()
                valStr = actPt._valsStr()

                dat[f'actPoint[{posStr}]'] = valStr
                msg.append(f"{indent*_IND}actPoint {posStr}: {valStr}")

            msg.append(f"{indent*_IND}")

        #----------------------------------------------------------------------
        # Include point and nested Markov details in full reports.
        #----------------------------------------------------------------------
        if histogram:

            msg.append(f"{indent*_IND}{60*'-'}")

            for point in self.points:

                #--------------------------------------------------------------
                # Prazdny riadok pred zmenou 1. urovne
                #--------------------------------------------------------------
                if indent == 0:
                    msg.append("|")

                #--------------------------------------------------------------
                # Riadok s informaciami o bode
                #--------------------------------------------------------------
                posStr = point._posStr()
                valStr = point._valsStr()

                dat[f'point[{posStr}]'] = valStr
                msg.append(f"{indent*_IND}point {posStr}: {valStr}")

                #--------------------------------------------------------------
                # Info o vnorenom Markov objekte, ak existuje
                #--------------------------------------------------------------
                mrk = point._vals['mrk'] if 'mrk' in point._vals else None

                if mrk is not None and isinstance(mrk, IMarkov):

                    res = mrk.info(indent=indent+1, full=True)

                    dat[f'point[{posStr}].mrk'] = res['dat']
                    msg.extend(res['msg'])

                #--------------------------------------------------------------

        #----------------------------------------------------------------------
        logger.info(f"{self.param['name']['value']}.info: Created info")
        return {'res': 'OK', 'dat': dat, 'msg': msg}

    #--------------------------------------------------------------------------
    def actPoints(self) -> list:
        """Returns list of the active Points in the Markov process.
        List is achieved by recursively collecting active points from the current Markov analyser and any nested analysers.
        This list is different from the list of self.obsVals; obsVals is list of potential values to observe only.
        """

        logger.debug(f"{self.param['name']['value']}.actPoints:")
        toRet = []

        #---------------------------------------------------------------------
        # If there is no active point, return an empty list
        #---------------------------------------------------------------------
        if self.actPoint is None:
            logger.info(f"{self.param['name']['value']}.actPoints: [No active point]")
            return toRet

        #---------------------------------------------------------------------
        # If there is an active point, initialise list
        #---------------------------------------------------------------------
        toRet = [self.actPoint]

        #---------------------------------------------------------------------
        # If there is a Markov analyser for the next dimension, dive into it
        #---------------------------------------------------------------------
        mrk = self.actPoint._vals['mrk']

        if mrk is not None and isinstance(mrk, IMarkov):  # Default hodnota po InitAdd je 0
            toRet.extend(mrk.actPoints())

        #---------------------------------------------------------------------
        logger.info(f"{self.param['name']['value']}.actPoints: Found {len(toRet)} active Points")
        return toRet

    #==========================================================================
    # IMarkov methods
    #--------------------------------------------------------------------------
    def observe(self, val:int) -> bool:
        """Add new observation to the Markov analyser.

        1. Move the observation window forward one step.
        2. Activate the corresponding points and update their observation counts.
        3. Return True if the observation was successful, False otherwise.
        """

        #----------------------------------------------------------------------
        # Kontrola platnosti vstupnej hodnoty - nesmie byt Bool ani ine typy okrem int
        #----------------------------------------------------------------------
        if not isinstance(val, int) or isinstance(val, bool):
            logger.error(f"{self.param['name']['value']}.observe: Invalid value '{val}'")
            return False

        #----------------------------------------------------------------------
        logger.debug(f"{self.param['name']['value']}.observe: val={val}")

        #----------------------------------------------------------------------
        # Move one step forward and observe the new value
        #----------------------------------------------------------------------
        if self._moveFwd(val=val, observe=True, generate=False) is None:
            return False

        #----------------------------------------------------------------------
        logger.debug(f"{self.param['name']['value']}.observe: '{val}' added")
        return True

    #--------------------------------------------------------------------------
    def evaluate(self, val:int) -> dict|None:
        """Evaluate an observation in the Markov analyser.

        1. Move the observation window forward one step.
        2. Activate the corresponding points and obtain their characteristics.
        3. Return the characteristics dict if successful, None otherwise.
        4. Return characteristics dict or None if evaluation failed.
        """

        #----------------------------------------------------------------------
        # Kontrola platnosti vstupnej hodnoty - nesmie byt Bool ani ine typy okrem int
        #----------------------------------------------------------------------
        if not isinstance(val, int) or isinstance(val, bool):
            logger.error(f"{self.param['name']['value']}.evaluate: Invalid value '{val}'")
            return None

        #----------------------------------------------------------------------
        logger.debug(f"{self.param['name']['value']}.evaluate: val={val}")

        #----------------------------------------------------------------------
        # Kontrola potreby recompute
        #----------------------------------------------------------------------
        if self.needCompute: self._compute()

        #----------------------------------------------------------------------
        # Move one step forward and obtain the characteristics of the activated points
        #----------------------------------------------------------------------
        toRet = self._moveFwd(val=val, observe=False, generate=False)

        #----------------------------------------------------------------------
        logger.debug(f"{self.param['name']['value']}.evaluate: '{val}' evaluated")
        return toRet

    #--------------------------------------------------------------------------
    def generate(self, val:int)->int|None:
        """Generate value of the next observation from the Markov analyser.

        1. Move the observation window forward one step.
        2. Activate the corresponding points and generate next value predictions based on markov probabilities.
        3. Return generated value if the generation was successful, None otherwise.
        """

        #----------------------------------------------------------------------
        # Kontrola platnosti vstupnej hodnoty - nesmie byt Bool ani ine typy okrem int
        #----------------------------------------------------------------------
        if not isinstance(val, int) or isinstance(val, bool):
            logger.error(f"{self.param['name']['value']}.generate: Invalid value '{val}' type of {type(val)}")
            return None

        #----------------------------------------------------------------------
        logger.debug(f"{self.param['name']['value']}.generate: val={val}")

        #----------------------------------------------------------------------
        # Kontrola potreby recompute
        #----------------------------------------------------------------------
        if self.needCompute: self._compute()

        #----------------------------------------------------------------------
        # Move one step forward and observe the new value
        #----------------------------------------------------------------------
        resp = self._moveFwd(val=val, observe=True, generate=True)

        if resp is None:
            return None

        toRet = resp['generated']

        #----------------------------------------------------------------------
        logger.debug(f"{self.param['name']['value']}.generate: '{val}' generated value '{toRet}'")
        return toRet  # Return the generated value from the response

    #--------------------------------------------------------------------------
    def maxForce(self, minForce=0.1, minObs=10, maxPatterns=0) -> dict:
        """Returns dict of patterns with maximum force in the Markov analyser.

        Crawls through all patterns in the Markov analyser and returns those with force >= minForce and observations >= minObs.
        Pattern is represented as a tuple of values in the Markov process, e.g. (val1, val2, ..., valN),
        it can be length 1 to dim

        Returns toRet[pattern] = {'frc': force, 'obs': obs, 'pro': pro}
        Returned dict is sorted by force in descending order.
        If maxPatterns > 0, returns only the first maxPatterns entries.
        """

        logger.info(f"{self.param['name']['value']}.maxForce: minForce={minForce}, minObs={minObs}, maxPatterns={maxPatterns}")

        #----------------------------------------------------------------------
        # Collect all patterns recursively
        #----------------------------------------------------------------------
        toRet = self._maxForceRecursive(minForce=minForce, minObs=minObs, pattern=())

        #----------------------------------------------------------------------
        # Sort by force in descending order
        #----------------------------------------------------------------------
        sorted_toRet = dict(sorted(toRet.items(), key=lambda x: x[1]['frc'], reverse=True))

        #----------------------------------------------------------------------
        # Limit to maxPatterns if specified
        #----------------------------------------------------------------------
        if maxPatterns > 0:
            sorted_toRet = dict(list(sorted_toRet.items())[:maxPatterns])

        #----------------------------------------------------------------------
        logger.info(f"{self.param['name']['value']}.maxForce: Found {len(sorted_toRet)} patterns with force >= {minForce}")
        return sorted_toRet

    #--------------------------------------------------------------------------
    # Internal methods for IMarkov
    #--------------------------------------------------------------------------
    def _moveFwd(self, val:int, *, observe:bool=False, generate:bool=False) -> dict|None:
        """Move values of the chain of Markov analysers forward with the new observation value.

        1. Move window of values to be observed forward one step
           val -> obsVals[0] -> obsVals[1] -> ... (maximum _DIM_MAX values)

        2. Activate the InfoPoints in each dimension according to the shifted values.

        3. Returns the characteristics dict of the activated InfoPoint if successful, None otherwise.
        """

        logger.debug(f"{self.param['name']['value']}.__moveFwd: val={val}")

        #----------------------------------------------------------------------
        # Move one step forward = new value is new head of the list, old values are shifted to the right
        # List has max length = _DIM_MAX, older values are discarded
        #----------------------------------------------------------------------
        self.obsVals = ([val] + self.obsVals)[:_DIM_MAX]

        #----------------------------------------------------------------------
        # Activate internal state of the Markov analyser according to the shifted values in obsVals
        #----------------------------------------------------------------------
        return self._activate(obsVals=self.obsVals.copy(), observe=observe, generate=generate)

    #--------------------------------------------------------------------------
    def _activate(self, obsVals:list, *, observe:bool=False, generate:bool=False) -> dict|None:
        """Activate the Markov analyser according to the list of values in obsVals.

        1. For each dimension of the Markov process, find or create InfoPoint with val == obsVals[dim].

        2. If values remain and this is not the last dimension, create the next
           Markov analyser and dive into it.

        3. If observe==True, update the observation count for the activated InfoPoint
           and total observation count for this dimension.

        4. If generate==True, generate the next value based on the activated InfoPoint.

        5. Otherwise, return dict of characteristics if activation was successful, None otherwise.
        """

        logger.debug(f"{self.param['name']['value']}._activate: obsVals={obsVals}, observe={observe}, generate={generate}")
        toRet = None

        #----------------------------------------------------------------------
        # Check length of the actVals list
        #----------------------------------------------------------------------
        if len(obsVals) == 0:
            logger.error(f"{self.param['name']['value']}._activate: obsVals list is empty, cannot activate")
            return None

        #----------------------------------------------------------------------
        # Pop the leftmost value from obsVals and use it as the new observation value for this dimension
        #----------------------------------------------------------------------
        val = obsVals.pop(0)
        logger.debug(f"{self.param['name']['value']}._activate: val={val}")

        #----------------------------------------------------------------------
        # Find/Create InfoPoint with pos == val in this dimension of the Markov process
        #----------------------------------------------------------------------
        self.actPoint = self._getPoint(val=val, create=True)

        if self.actPoint is None:
            logger.error(f"{self.param['name']['value']}._activate: Failed to find or add InfoPoint with pos={val} to the Markov analyser")
            return None

        #----------------------------------------------------------------------
        # If observe is True, update the observation count for the activated InfoPoint and total observation count for this dimension
        #----------------------------------------------------------------------
        if observe:
            self.totObs                += 1
            self.actPoint._vals['obs'] += 1
            self.needCompute = True

        #----------------------------------------------------------------------
        # If some obsValue left, try to dive into the next dimension
        #----------------------------------------------------------------------
        if len(obsVals) > 0:

            #------------------------------------------------------------------
            # Try to get the Markov analyser for the next dimension
            #------------------------------------------------------------------
            nextMark = self.actPoint._vals.get('mrk', None)

            if nextMark is not None and isinstance(nextMark, IMarkov):

                #--------------------------------------------------------------
                # Markov analyser for the next dimension does exist already
                #--------------------------------------------------------------
                toRet = nextMark._activate(obsVals=obsVals, observe=observe, generate=generate)

            else:
                #--------------------------------------------------------------
                # Markov analyser for the next dimension does not exist, create it
                #--------------------------------------------------------------

                nextMark = IMarkov(name=f"{self.param['name']['value']}/({val})", register=False)
                self.actPoint.setVal('mrk', nextMark)


            #------------------------------------------------------------------
            # Return result from the next dimension
            #------------------------------------------------------------------

        else:
            #------------------------------------------------------------------
            # If generated, generate the next value and store it in the characteristics
            #------------------------------------------------------------------
            if generate:

                generatedVal = self._generateNext()
                toRet = {'generated': generatedVal}

            else:
                #--------------------------------------------------------------
                # Return dict of characteristics for the activated InfoPoint
                #--------------------------------------------------------------
                toRet = self.actPoint._vals

        #----------------------------------------------------------------------
        logger.debug(f"{self.param['name']['value']}._activate: {toRet}")
        return toRet

    #--------------------------------------------------------------------------
    def _compute(self, mrkPro=1.0):
        """Recalculate all probabilities and forces for all points in this Markov layer.

        This method propagates probability (mrkPro) associated with this Markov analyser
        from parent dimension through all points and their nested Markov objects.

        Args:
            mrkPro   (float): Probability asociated with this Markov analyser (default: 1.0 at root level)
        """

        logger.debug(f"{self.param['name']['value']}._compute: mrkPro={mrkPro}")

        #----------------------------------------------------------------------
        # Set local probability (mrkPro) associated with this Markov analyser
        #----------------------------------------------------------------------
        self.mrkPro = mrkPro

        #----------------------------------------------------------------------
        # Recalculate probability for all points in this markov analyser
        #----------------------------------------------------------------------
        for point in self.points:

            # Local probability: P(X_i | ...) = obs / totObs
            point._vals['loc'] = point._vals['obs'] / self.totObs if self.totObs > 0 else 0.0

            # Joint probability: P(X_1, ..., X_i) = mrkPro * P(X_i | ...)
            point._vals['pro'] = mrkPro * point._vals['loc']

        #----------------------------------------------------------------------
        # Recalculate forces for all points in this markov analyser
        #----------------------------------------------------------------------
        for point in self.points:

            #------------------------------------------------------------------
            # Initialise force for this point
            #------------------------------------------------------------------
            force = 0

            #------------------------------------------------------------------
            # Sum all contributions to the force for this point
            #------------------------------------------------------------------
            for othPoint in self.points:

                if othPoint is not point:

                    dLoc = othPoint._vals['loc'] - point._vals['loc']  # Rozdiel lokálnych pravdepodobností
                    dVal = othPoint._pos ['x']   - point._pos['x']     # Rozdiel pozícií bodov v osi x

                    force += dLoc / dVal   # val pre rozne points v tom istom mrk nemozu byt rovnake

            #------------------------------------------------------------------
            # Set this point's force
            #------------------------------------------------------------------
            point._vals['for'] = force

        #----------------------------------------------------------------------
        # Recursively actualize nested Markov object for each point
        #----------------------------------------------------------------------
        for point in self.points:

            #------------------------------------------------------------------
            # Retrieve the nested Markov object for this point
            #------------------------------------------------------------------
            mrk = point._vals['mrk']

            if mrk is not None and isinstance(mrk, IMarkov):

                #--------------------------------------------------------------
                # Retrieve joint probability of this point as the probability for the nested Markov object
                #--------------------------------------------------------------
                newMrkPro = point._vals['pro']

                mrk.setNamePro(newMrkPro)
                mrk._compute(mrkPro=newMrkPro)

        #----------------------------------------------------------------------
        self.needCompute = False
        logger.debug(f"{self.param['name']['value']}._compute: Probabilities and forces recalculated for {len(self.points)} points")

    #--------------------------------------------------------------------------
    def _generateNext(self)->int:
        """Generate the next value based on the current InfoPoint's values.
        Returns generated integer value
        """

        logger.debug(f"{self.param['name']['value']}._generateNext:")
        toRet = None

        #----------------------------------------------------------------------
        # Generate random float between 0 and 1
        #----------------------------------------------------------------------
        randFloat = rnd.uniform(0, 1)

        #----------------------------------------------------------------------
        # Pick integer based on ordered probabilities v this Markov analyser in self.actPoint
        #----------------------------------------------------------------------
        cumPro = 0

        for point in self.points:

            #------------------------------------------------------------------
            # Accumulate local probability as we iterate through the points
            #------------------------------------------------------------------
            cumPro += point._vals['loc']

            #------------------------------------------------------------------
            # If cumulative probability exceeds random float, select this point
            #------------------------------------------------------------------
            if cumPro >= randFloat:
                toRet = point.pos('x')
                break

        #----------------------------------------------------------------------
        # Kontrola vybratia bodu
        #----------------------------------------------------------------------
        if toRet is None:

            #------------------------------------------------------------------
            # If we reach here, it means the random float was not less than cumulative probability
            # This can happen due to rounding errors, so we default to the last point
            #------------------------------------------------------------------
            toRet = point.pos('x')

        #----------------------------------------------------------------------
        logger.debug(f"{self.param['name']['value']}._generateNext: returning {toRet}")
        return toRet

    #--------------------------------------------------------------------------
    def _maxForceRecursive(self, minForce=0.1, minObs=10, pattern=()):
        """Helper method to recursively crawl through all Markov patterns.

        Args:
            minForce (float): Minimum absolute value of the force threshold
            minObs     (int): Minimum observations threshold
            pattern  (tuple): Current pattern being built

        Returns:
            dict: Patterns found at this level and nested levels
        """

        logger.debug(f"{self.param['name']['value']}._maxForceRecursive: minForce={minForce}, minObs={minObs}, pattern={pattern}")
        toRet = {}

        #----------------------------------------------------------------------
        # Process all points in this level
        #----------------------------------------------------------------------
        for point in self.points:

            val = point.pos('x')
            new_pattern = pattern + (val,)

            frc = point._vals['for']
            obs = point._vals['obs']
            pro = point._vals['pro']

            #------------------------------------------------------------------
            # Add this pattern if it meets minForce threshold
            if abs(frc) >= minForce and obs >= minObs:
                toRet[new_pattern] = {'frc': frc, 'obs': obs, 'pro': pro}

            #------------------------------------------------------------------
            # Recursively process nested Markov if it exists
            #------------------------------------------------------------------
            mrk = point._vals['mrk']

            if mrk is not None and isinstance(mrk, IMarkov):
                nested = mrk._maxForceRecursive(minForce=minForce, minObs=minObs, pattern=new_pattern)
                toRet.update(nested)

        #----------------------------------------------------------------------
        return toRet

    #--------------------------------------------------------------------------
    def _discrimination(self)->float:

        """Computes the discrimination <0,1> for selected point in this Markov analyser
        """
        logger.debug(f"{self.param['name']['value']}._discrimination")

        # Implement the discrimination computation logic here
        return NotImplemented

    #--------------------------------------------------------------------------
    # Markov data manipulation
    #--------------------------------------------------------------------------
    def _getPoint(self, val:int, create=False):
        """Returns InfoPoint in this Markov analyser with pos = val.
        If create is True, creates new InfoPoint with pos = val if it does not exist.
        If create is False, returns None if InfoPoint with pos = val does not exist.
        """

        logger.debug(f"{self.param['name']['value']}._getPoint: val={val} with create={create}")

        #----------------------------------------------------------------------
        # Find InfoPoint with pos == val
        #----------------------------------------------------------------------
        pointIdx = self._idxByAxeVal(axeKey='x', axeVal=val)

        #----------------------------------------------------------------------
        # InfoPoint with pos == val does not exists
        #----------------------------------------------------------------------
        if pointIdx is None:

            if create:
                #--------------------------------------------------------------
                # Create new InfoPoint with pos == val
                #--------------------------------------------------------------
                point = self.initAdd(axeVal=val)

                #--------------------------------------------------------------
                # Compute equal probability for all points in this Markov analyser
                #--------------------------------------------------------------
                if point is not None:
                    self.eqProb = 1 / len(self.points) if len(self.points) > 0 else 1

                #--------------------------------------------------------------
                return point

            else:
                return None

        else:
            #------------------------------------------------------------------
            # InfoPoint with pos == val exists
            #------------------------------------------------------------------
            return self.points[pointIdx]

    #--------------------------------------------------------------------------
    def _idxByAxeVal(self, axeKey:str, axeVal:float) -> int|None:
        """Returns index in axe for respective coordinate.
           If axeKey is not in the schema, returns None.
           Return only exact match of pos == axeVal, otherwise returns None.
           This is overloaded method from InfoData, because in Markov analyser uses
           non-equidistant axes, so the index can not be calculated by (axeVal-axeOrig)/diff
           and must be found by iterating through the points.
        """

        logger.debug(f"{self.param['name']['value']}._idxByAxeVal: axeKey={axeKey}, axeVal={axeVal}")
        toRet = None

        #----------------------------------------------------------------------
        # Kontrola existencie osi
        #----------------------------------------------------------------------
        if axeKey not in self._cnts.keys():
            logger.error(f"{self.param['name']['value']}._idxByAxeVal: Axe '{axeKey}' is not in InfoData axes {list(self._cnts.keys())}")
            return toRet

        #----------------------------------------------------------------------
        # Prechadzam vsetky InfoPoints az po _pos[axeKey] == axeVal
        #----------------------------------------------------------------------
        for idx, point in enumerate(self.points):

            if point._pos[axeKey] == axeVal:
                toRet = idx
                break

        #----------------------------------------------------------------------
        logger.debug(f"{self.param['name']['value']}._idxByAxeVal: axeKey={axeKey}, axeVal={axeVal} -> idx={toRet}")
        return toRet

    #==========================================================================
    # Dynamics methods for IMarkov
    #--------------------------------------------------------------------------
    def mapSetMethods(self) -> dict:
        "Returns map of methods setting keyed value to function value for respective parameters"

        methods = super().mapSetMethods()


        return methods

    #==========================================================================
    # IMarkov methods to apply in Dynamics methods
    #--------------------------------------------------------------------------

    #==========================================================================
    # Internal tools
    #--------------------------------------------------------------------------

    #==========================================================================
    # Persistency methods
    #--------------------------------------------------------------------------

#==============================================================================
# Inicializacia modulu
#------------------------------------------------------------------------------
print(f"IMarkov ver {_VER}")

if __name__ == '__main__':

    logger.info("Testing IMarkov class")

    #--------------------------------------------------------------------------
    # Test of the IMarkov class
    #--------------------------------------------------------------------------
    imat = IMarkov(name='imatTest')

#==============================================================================
#                              END OF FILE
#------------------------------------------------------------------------------
